# R4.0.6 ModelEngine events + pinned Geyser public-API bridge

This is **internal integration code, not a deployable plugin/extension, complete resource pack, or proof of native acceptance**. It does not change the server or register itself. Coverage remains **938 candidates / 1,270 regular pending / 23 special pending / 0 active registrations**.

- [`R406GeyserBridge`](src/main/java/org/itemsadder/port/r406/geyser/R406GeyserBridge.java): public Geyser custom-definition/property registration and per-connection spawn-route support. A producer still has to declare a route before an actual supported Java carrier spawn; it cannot synthesize server entity IDs or add missing Java translators.
- [`R406ModelEngineEvents`](src/main/java/org/itemsadder/port/r406/geyser/R406ModelEngineEvents.java): an opt-in Bukkit `Listener` for the owner-pinned ModelEngine R4.0.6 `AddModelEvent` and `RemoveModelEvent`.

## What the ModelEngine events do—and do not do

The listener uses `MONITOR` priority and `ignoreCancelled=true`. It reports non-cancelled add/remove **requests** to a host-supplied observer and includes `AddModelEvent.isOverrideHitbox()`. It is not registered until an existing host plugin calls `register(Plugin)`; there is no plugin entrypoint, descriptor, or auto-bootstrap here. Callbacks execute on the same thread used to dispatch the event; do not assume it is always the primary server thread.

Read-only bytecode inspection of the pinned owner JAR (`5ace59c01bde6344feb8d5e244c3e73b0525c951a1a31b96c019df4eabd27ca0`) shows both events are dispatched inline before ModelEngine commits the operation:

- `ModeledEntityImpl.addModel`: `AddModelEvent` is dispatched and cancellation checked before `setModeledEntity`, `generateModel`, and insertion into its model map. The request can still fail later.
- `ModeledEntityImpl.removeModel`: `RemoveModelEvent` is dispatched and cancellation checked before the map removal and `setRemoved(true)`.

Therefore this path observes lifecycle intent, **not committed model state**. It does not replace or intercept another integration's `ActiveModel` renderer factory, wrap its existing `DisplayRenderer`, observe the Java parser callback, or supply model-frame snapshots. It also cannot retroactively change a carrier already spawned to a Geyser viewer. Observer callbacks execute synchronously on the Bukkit event-dispatch thread and must be short/nonblocking; this class performs no Geyser or network calls. Callback runtime failures are reported through the optional failure callback and are prevented from aborting ModelEngine's own event call.

## Test boundary

`tests.test_bedrock_r406_geyser` rebuilds the stage twice offline against the exact owner JAR, compile-only Spigot API, and pinned Geyser public source bundle. The event adapter test constructs and exercises the actual R4.0.6 `AddModelEvent` and `RemoveModelEvent` classes and checks listener annotations, cancellation, host-registration wiring, close behavior, and observer-failure isolation (**6 JVM cases / 44 checks**). Bukkit's singleton and plugin manager are proxies; the test invokes the actual `ModelEngineAPI.callEvent` method against that proxy manager. The test does **not** start Bukkit, dispatch through a live plugin manager, start Geyser, or connect a client. The report deliberately records live event dispatch as untested.

Reproduce:

```sh
.venv/bin/python -m unittest -v tests.test_bedrock_r406_geyser
.venv/bin/python -m unittest -v tests.test_bedrock_r406_producer
```

The source-only build is deterministic and fresh-output-only. It emits an internal `.r406-geyser-library.jar` and registration sidecar—not a plugin or `.mcpack`. Full carrier selection/producer, lifecycle wiring, resource-pack assembly, installed Geyser compatibility, and native client/performance acceptance remain open. See [`bridge/r406/README.md`](../r406/README.md) and [whole-port status](../../reports/BEDROCK-FULL-PREFLIGHT.md).
