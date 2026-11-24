# Phase 11 — Observer questions

**Pattern / focus:** Observer.

**Read first:** [Guide 11](../../materials/guides/11-observer.md) · [Requirements](requirements.md)

## How to answer

- Use your own wording. Do not paste teaching-example types (for example live auction bids) as if they were your greenhouse classes.
- When a question asks about _this application_, refer to the event bus, alerts, publishers, and the event feed from the lab.
- Short answers are fine when the question is narrow. Write a few sentences when it asks you to explain or compare.
- Write each answer inside the matching **Your Answer** note. Replace the placeholder; leave the question text unchanged.

## A. Pattern

1. State the intent of Observer in plain language. What is a **one-to-many** dependency here, and why must the subject notify dependents **without** knowing their concrete classes?

> [!NOTE]
> **_Your Answer_**
>
> Observer lets an object announce that something happened to many interested listeners. In this project, one event from the bus can reach alert persistence, threshold checking, and later WebSocket delivery. The publisher only knows the bus, so new listeners can be added without changing the service that created the event.

2. Name the participants (**subject / event bus**, **observer / subscriber**, **concrete observers**, **event**, **publisher**). What does `subscribe` / `unsubscribe` / `publish` (or `notify`) each do? This example’s `EventBus` implements `subscribe` and `publish` only.

> [!NOTE]
> **_Your Answer_**
>
> EventBus is the subject. MoistureThresholdSubscriber and AlertPersistenceSubscriber are concrete observers, and the event dataclasses carry the notification data. ReadingIngest, CommandService, and ActuatorStateService are publishers. Subscribe registers a handler for an event class, publish sends an event to its registered handlers, and unsubscribe would remove one. This small bus does not need unsubscribe yet.

3. When should you use Observer, and when should you skip it (only one listener forever; or you need a strict multi-step workflow with guaranteed order)?

> [!NOTE]
> **_Your Answer_**
>
> Observer is useful when several independent features may react to the same event and the publisher should stay decoupled from them. I would skip it when there will only be one simple call, or when the steps form one strict workflow where every step must complete in a guaranteed order. A normal service method is clearer for that kind of process.

## B. This phase of the application

4. Give at least two **domain events** you publish in this lab, including `reading.created` (only when `tracking_enabled` is true), a threshold-crossed event, command-failed, and `ActuatorStateChanged`. The persistence subscriber stores `state.changed` only when that state is `error`. Who publishes `reading.created`, and why do a manual read, the simulation sampler, and MQTT translation share that one ingest publish? Why must a publisher **not** import the alerts repository or the UI?

> [!NOTE]
> **_Your Answer_**
>
> The events are ReadingCreated, ThresholdCrossed, CommandFailed, and ActuatorStateChanged. ReadingIngest publishes ReadingCreated after storing a tracked device reading, so manual reads, the sampler, and MQTT translation all follow the same rule. Publishers only send domain events because importing alert storage or UI code would tightly couple them to one reaction and make other subscribers harder to add.

5. What does `AlertPersistenceSubscriber` (or your equivalent) do when it handles an event? Name the three stored rows: `threshold.crossed` / `warning` / `Moisture below zone low`, `command.failed` / `warning` / the failure message, and `state.changed` / `critical` / `Actuator entered error`. Why do alerts live in the `alerts` table so the event feed still shows them after a **refresh**?

> [!NOTE]
> **_Your Answer_**
>
> It converts relevant events into active database alerts. A threshold crossing is warning with Moisture below zone low, a command failure is warning with its error message, and an error state change is critical with Actuator entered error. Database rows survive browser refreshes and server restarts, unlike alerts kept only in React memory.

6. The dashboard Event feed **polls** `GET /api/alerts` every 5 seconds in this phase. `services/realtime.ts` is only a **stub**. Why is full WebSocket **not** required in this phase? What should Phase 12 plug into so you do **not** re-implement pub/sub inside socket handlers? Phase 12 subscribes a dashboard socket to this same bus, and the example publishes `AlertCreated` after each insert for that socket.

> [!NOTE]
> **_Your Answer_**
>
> This phase is about Observer and persisted alerts, so polling is enough to demonstrate the complete flow. Phase 12 should connect its WebSocket broadcaster to the same event bus. That keeps socket code as another subscriber instead of making it a second place that creates or decides events.

7. Describe the must-demo path: a **tracked** low-moisture reading leads to an alert row that appears in the feed after poll. Which objects collaborate (reading pipeline → bus → subscriber → API → UI), and which object must **not** write the alert directly? What is stored, and what is not published, when `tracking_enabled` is false?

> [!NOTE]
> **_Your Answer_**
>
> ReadingIngest stores the reading and publishes ReadingCreated. The bus sends it to the threshold subscriber, which publishes ThresholdCrossed, and the persistence subscriber saves the alert. GET /api/alerts returns it and EventFeed shows it on a poll. ReadingIngest must not write the alert directly. With tracking disabled, the reading row is still stored but ReadingCreated is not published, so no threshold alert is created.

## C. Compare, contrast, and scenarios

8. Contrast Observer with **Facade**. Facade simplifies **calling into** a subsystem. Observer **fans out** notifications after something happened. How do both appear in this greenhouse (Phase 7 overview vs this phase)?

> [!NOTE]
> **_Your Answer_**
>
> The Phase 7 facade gives the dashboard one simple overview call instead of making it coordinate many repositories. Observer works in the other direction by sending one event to several subscribers after something happens. Facade simplifies an incoming request, while Observer distributes an outgoing notification.

9. Contrast Observer with **Command**. Command captures **intent to act**. Observer propagates **outcomes**. How can `execute()` publish an event without the command class knowing who persists alerts?

> [!NOTE]
> **_Your Answer_**
>
> A command object represents the request to perform an actuator action. After the application service sees that execution failed or a state was saved, it publishes an outcome event to EventBus. The command and service do not know which subscriber will store an alert because the bus handles that connection.

10. One subscriber throws during `notify` / `publish` and aborts the loop, so later subscribers never run. Why is that a trap? What should the bus do so a failing alert writer does not block metrics (or later WebSocket) subscribers?

> [!NOTE]
> **_Your Answer_**
>
> One broken subscriber should not prevent unrelated reactions from receiving the event. The bus should catch and log each handler error, then continue with the remaining handlers in subscription order. This keeps a failed alert writer from also stopping metrics or WebSocket delivery.
