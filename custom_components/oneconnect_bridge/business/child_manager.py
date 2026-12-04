from __future__ import annotations

import hashlib
import json
import logging
import secrets
from threading import Event, Lock, RLock

from ..core.cloud_runtime import (
    CloudM2MClient,
    CloudRuntimeError,
    OnlineChildCommand,
)
from ..const import MAX_CHILD_DEVICES_PER_GATEWAY
from ..storage import GatewayStore
from .child_protocol import (
    ChildIdentity,
    ChildMaterial,
    ChildProtocolError,
    build_batch_bind_request,
    build_batch_delete_request,
    build_child_command_response,
    build_data_sync_request,
    build_dev_info_sync_request,
    build_room_update_request,
    build_status_sync_request,
    decode_child_command,
    material_from_storage,
    parse_batch_bind_response,
)
from .models import ChildPlan, GatewayPlan


_LOGGER = logging.getLogger(__name__)


class ChildManager:
    """Register desired children through the already authenticated parent session."""

    def __init__(self, store: GatewayStore, plan: GatewayPlan) -> None:
        self.store = store
        self.plan = plan
        self._materials: dict[str, tuple[object, ChildIdentity, ChildMaterial]] = {}
        self._entity_bridge = None
        self._data_sequence = 0x2E
        self._sequence_lock = Lock()
        self._lock = RLock()
        self._client: CloudM2MClient | None = None
        self._access_token: str | None = None
        self.registered_paths: set[str] = set()
        self._pending_state: dict[str, dict[str, dict[str, object]]] = {}

    def set_entity_bridge(self, entity_bridge) -> None:
        """Attach the HA adapter used for initial state and commands."""

        self._entity_bridge = entity_bridge

    def register_on_session(
        self,
        client: CloudM2MClient,
        access_token: str,
        *,
        integration_version: str,
        hardware_version: str,
    ) -> bool:
        """Prepare all declared children before removing obsolete registrations."""

        if len(self.plan.children) > MAX_CHILD_DEVICES_PER_GATEWAY:
            _LOGGER.error(
                "Gateway %s child mapping has %d children; maximum is %d",
                client.serial_number,
                len(self.plan.children),
                MAX_CHILD_DEVICES_PER_GATEWAY,
            )
            return False

        self.registered_paths.clear()
        with self._lock:
            self._client = client
            self._access_token = access_token

        success = True
        for child in self.plan.children:
            try:
                self._register_one(
                    client,
                    access_token,
                    child,
                    integration_version=integration_version,
                    hardware_version=hardware_version,
                )
            except Exception as error:  # noqa: BLE001 - one child must not kill parent
                success = False
                _LOGGER.error(
                    "Child %s for gateway %s failed during registration: %s",
                    child.key,
                    client.serial_number,
                    error,
                )
        return success

    def _register_one(
        self,
        client: CloudM2MClient,
        access_token: str,
        child: ChildPlan,
        *,
        integration_version: str,
        hardware_version: str,
    ) -> None:
        product = (child.product.prod_id, child.product.sub_prod_id)
        product_key = hashlib.sha256(json.dumps(product).encode("utf-8")).hexdigest()
        child_root = f"children/{child.key}"
        material_path = f"{child_root}/bindings/{product_key}.json"
        stored = self.store.read_json(material_path)

        if stored is None:
            # Existing registrations keep their cloud identity and file layout
            # until that product is removed from the mapping.
            legacy_path = f"{child_root}/material.json"
            legacy_material = self.store.read_json(legacy_path)
            legacy_identity = self.store.read_json(f"{child_root}/identity.json")
            legacy = legacy_identity if legacy_identity is not None else legacy_material
            if legacy is not None and (
                legacy.get("product_id"), legacy.get("sub_product_id")
            ) == product:
                if legacy_material is None:
                    raise ChildProtocolError(
                        f"stored identity for {child.key} has no material; restore "
                        f"{legacy_path} or clear the stored child identity before binding it again"
                    )
                identity = self._identity_from_storage(child.key, legacy)
                material_path = legacy_path
                stored = legacy_material
            else:
                identity = self._new_identity(child)
        else:
            identity = self._identity_from_storage(child.key, stored)

        if stored is not None:
            material = material_from_storage(stored)
            if (
                material.serial_number != identity.serial_number
                or material.udid != identity.udid
                or (identity.product_id, identity.sub_product_id) != product
            ):
                raise ChildProtocolError(
                    f"stored material for {child.key} does not match its identity"
                )
        else:
            response = client.request(
                "child_batch_bind",
                build_batch_bind_request(
                    access_token=access_token,
                    token=secrets.token_bytes(2),
                    identity=identity,
                    plan=child,
                    firmware_version=integration_version,
                    hardware_version=hardware_version,
                    software_version=integration_version,
                ),
            )
            material = parse_batch_bind_response(response, identity=identity)
            # Persist the new registration before activation. A failed reload
            # can retry it without losing the previous product's credentials.
            try:
                self.store.write_json(
                    material_path,
                    material.as_storage(
                        product_id=identity.product_id,
                        sub_product_id=identity.sub_product_id,
                    ),
                )
            except OSError:
                try:
                    if not self.store.path(material_path).is_file():
                        _delete_cloud_registration(
                            client,
                            access_token,
                            material,
                            "child_batch_delete_failed_registration",
                        )
                except (OSError, ValueError, CloudRuntimeError) as error:
                    _LOGGER.warning(
                        "Could not undo registration for child %s: %s", child.key, error
                    )
                raise

        self._activate_child(
            client,
            access_token,
            child,
            identity,
            material,
            integration_version=integration_version,
            hardware_version=hardware_version,
        )
        self.registered_paths.add(material_path)

    def _activate_child(
        self,
        client: CloudM2MClient,
        access_token: str,
        child: ChildPlan,
        identity: ChildIdentity,
        material: ChildMaterial,
        *,
        integration_version: str,
        hardware_version: str,
    ) -> None:
        """Publish identity and initial state for one already-bound child."""

        dev_info = client.request(
            "child_dev_info_sync",
            build_dev_info_sync_request(
                access_token=access_token,
                token=secrets.token_bytes(2),
                identity=identity,
                material=material,
                plan=child,
                firmware_version=integration_version,
                hardware_version=hardware_version,
                software_version=integration_version,
            ),
        )
        if dev_info.get("errcode") != 0:
            raise CloudRuntimeError(
                f"child {child.key} devInfoSync errcode {dev_info.get('errcode')}"
            )

        # Accept observed statusSync errcode 1000 because the SDK still registers the child.
        status = client.request(
            "child_status_sync",
            build_status_sync_request(
                access_token=access_token,
                token=secrets.token_bytes(2),
                material=material,
            ),
        )
        _LOGGER.info(
            "Child %s registered for gateway %s (devInfoSync=%s, statusSync=%s)",
            child.key,
            client.serial_number,
            dev_info.get("errcode"),
            status.get("errcode"),
        )
        if status.get("errcode") not in {0, 1000}:
            raise CloudRuntimeError(
                f"child {child.key} statusSync errcode {status.get('errcode')}"
            )
        with self._lock:
            self._materials[material.dev_id] = (child, identity, material)
        self._flush_pending_state(child.key, client)
        if child.room:
            try:
                room_response = client.request(
                    "child_room_updated",
                    build_room_update_request(
                        access_token=access_token,
                        token=secrets.token_bytes(2),
                        material=material,
                        room=child.room,
                    ),
                )
                if room_response.get("errcode") != 0:
                    _LOGGER.warning(
                        "Child %s room update returned %s",
                        child.key,
                        room_response.get("errcode"),
                    )
                else:
                    _LOGGER.debug(
                        "Child %s room update accepted room=%s",
                        child.key,
                        child.room,
                    )
            except Exception as error:  # noqa: BLE001 - room metadata must not kill child
                _LOGGER.warning(
                    "Child %s room update failed: %s",
                    child.key,
                    error,
                )
        if self._entity_bridge is not None:
            initial_state = self._entity_bridge.read_child_state(child)
            _LOGGER.debug(
                "Child %s initial HA state before dataSync: %s",
                child.key,
                initial_state,
            )
            for service_id, data in initial_state.items():
                try:
                    _LOGGER.debug(
                        "Child %s sending initial dataSync sid=%s data=%s",
                        child.key,
                        service_id,
                        data,
                    )

                    response = client.request(
                        f"child_data_sync_{service_id}",
                        build_data_sync_request(
                            access_token=access_token,
                            token=secrets.token_bytes(2),
                            child=child,
                            material=material,
                            service_id=service_id,
                            data=data,
                            sequence=self._next_data_sequence(),
                        ),
                    )
                    if response.get("errcode") != 0:
                        _LOGGER.warning(
                            "Child %s initial %s dataSync returned %s",
                            child.key,
                            service_id,
                            response.get("errcode"),
                        )
                    else:
                        _LOGGER.debug(
                            "Child %s initial dataSync accepted sid=%s",
                            child.key,
                            service_id,
                        )
                except Exception as error:  # noqa: BLE001 - state is best effort
                    _LOGGER.warning(
                        "Child %s initial %s state sync failed: %s",
                        child.key,
                        service_id,
                        error,
                    )

    def handle_cloud_command(
        self, client: CloudM2MClient, message
    ) -> OnlineChildCommand | None:
        """Convert one child M2M command into HA work and an ACK."""

        try:
            command = decode_child_command(
                message, known_dev_ids=set(self._materials)
            )
        except ChildProtocolError as error:
            _LOGGER.warning("Unable to decode child cloud command: %s", error)
            return None
        if command is None:
            return None
        if client.online_access_token is None:
            return None
        child, _identity, _material = self._materials[command.dev_id]
        if self._entity_bridge is not None:
            def post_ack(ready_client: CloudM2MClient) -> None:
                try:
                    self._entity_bridge.apply_child_command(
                        child, command.service_id, command.payload
                    )
                    state = self._entity_bridge.read_child_state(child)
                    self.enqueue_state_snapshot(
                        child.key, state, client=ready_client
                    )
                except Exception as error:  # noqa: BLE001 - ACK already returned
                    _LOGGER.error(
                        "HA command handling failed for child %s: %s",
                        child.key,
                        error,
                    )
        else:
            post_ack = None
        response = build_child_command_response(
            command=command,
            access_token=client.online_access_token,
            sequence=client.next_child_response_sequence(),
        )
        _LOGGER.debug(
            "Child command ACK ready child=%s sid=%s",
            child.key,
            command.service_id,
        )
        return OnlineChildCommand(response=response, post_ack=post_ack)

    def enqueue_state_snapshot(
        self,
        child_key: str,
        state: dict[str, dict[str, object]],
        *,
        client: CloudM2MClient | None = None,
    ) -> bool:
        """Queue an HA-originated state snapshot on the parent cloud worker."""

        with self._lock:
            active_client = client or self._client
            access_token = self._access_token
            child = next((item for item in self.plan.children if item.key == child_key), None)
            material_record = next(
                (record for record in self._materials.values() if record[0].key == child_key),
                None,
            )
        if active_client is None or not access_token or child is None or material_record is None:
            with self._lock:
                self._pending_state[child_key] = state
            _LOGGER.debug(
                "Skipping HA state snapshot child=%s: cloud child session is not ready",
                child_key,
            )
            return False
        material = material_record[2]
        requests = []
        for service_id, data in state.items():
            requests.append(
                build_data_sync_request(
                    access_token=access_token,
                    token=secrets.token_bytes(2),
                    child=child,
                    material=material,
                    service_id=service_id,
                    data=data,
                    sequence=self._next_data_sequence(),
                )
            )
        active_client.enqueue_child_state_requests(requests)
        _LOGGER.debug(
            "Queued HA state snapshot child=%s services=%s",
            child_key,
            list(state),
        )
        return True

    def _flush_pending_state(self, child_key: str, client: CloudM2MClient) -> None:
        with self._lock:
            state = self._pending_state.pop(child_key, None)
        if state:
            self.enqueue_state_snapshot(child_key, state, client=client)

    def _next_data_sequence(self) -> bytes:
        with self._sequence_lock:
            value = bytes((self._data_sequence,))
            self._data_sequence = (self._data_sequence + 1) & 0xFF
            return value

    def _identity_from_storage(self, child_key: str, stored) -> ChildIdentity:
        try:
            identity = ChildIdentity(
                serial_number=str(stored["serial_number"]),
                udid=str(stored["udid"]),
                product_id=str(stored["product_id"]),
                sub_product_id=str(stored["sub_product_id"]),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise ChildProtocolError(
                f"stored identity for {child_key} is incomplete"
            ) from error
        return identity

    @staticmethod
    def _new_identity(child) -> ChildIdentity:
        return ChildIdentity(
            serial_number=secrets.token_hex(12).upper(),
            udid=secrets.token_hex(32),
            product_id=child.product.prod_id,
            sub_product_id=child.product.sub_prod_id,
        )


def prune_child_registrations(
    store: GatewayStore,
    client: CloudM2MClient,
    access_token: str,
    material_paths: list[tuple[str, str]],
    registered_paths: set[str],
    stop_event: Event,
) -> tuple[str, ...]:
    """Retain failed deletions on disk so the next reload can retry them."""
    failed: list[str] = []
    for child_key, relative in material_paths:
        if relative in registered_paths:
            continue
        if stop_event.is_set():
            failed.append(child_key)
            continue
        try:
            stored = store.read_json(relative)
            if stored is None:
                continue
            material = material_from_storage(stored)
            if stop_event.is_set():
                failed.append(child_key)
                continue
            _delete_cloud_registration(
                client, access_token, material, "child_batch_delete_removed",
            )
            # A replacement runtime may now own this registration's storage.
            if stop_event.is_set():
                failed.append(child_key)
                continue
            store.remove_child_material(child_key, relative)
        except (ValueError, OSError, CloudRuntimeError) as error:
            failed.append(child_key)
            _LOGGER.warning("Unable to remove child %s from cloud: %s", child_key, error)
        else:
            _LOGGER.info("Removed obsolete registration for child %s", child_key)
    return tuple(dict.fromkeys(failed))


def _delete_cloud_registration(
    client: CloudM2MClient, access_token: str, material: ChildMaterial, stage: str
) -> None:
    response = client.request(
        stage,
        build_batch_delete_request(
            access_token=access_token,
            token=secrets.token_bytes(2),
            material=material,
        ),
    )
    errcode = response.get("errcode")
    if type(errcode) is not int or errcode != 0:
        raise CloudRuntimeError(f"cloud returned deletion errcode {errcode}")
