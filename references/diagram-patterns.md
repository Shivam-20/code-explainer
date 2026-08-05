# Diagram patterns (Mermaid cookbook)

Pick the diagram type by what the code actually does, not by habit. Then copy the matching
template, fill in real names, and keep it under 12 nodes.

## Decision table

| Code shape                                  | Use                    | When to skip                         |
|---------------------------------------------|------------------------|--------------------------------------|
| branches, loops, decisions, data transforms | `flowchart TD`         | trivial linear code (just describe it)|
| ≥2 actors/services/async boundaries talk    | `sequenceDiagram`      | single-threaded, single-actor code   |
| types, inheritance, composition, interfaces | `classDiagram`         | no interesting types (procedural)    |
| object lifecycle, status fields, enums      | `stateDiagram-v2`      | no state machine                      |
| records, DB tables, relations               | `erDiagram`            | no persisted/shared data             |
| modules, services, bounded contexts         | `flowchart` + subgraphs| single module                         |
| who-calls-who (Deep tier)                   | `flowchart` (call graph)| skip at lower tiers                  |

Rule of thumb: **one diagram per question**. "How does data flow?" → flowchart. "Who talks to
whom and in what order?" → sequence. "What types exist?" → class. Don't cram two questions
into one diagram.

## General rules

- **≤12 nodes per diagram.** If larger, split into an overview + per-subsystem details.
- **Short labels.** Use real symbol names, not essays. Move detail into the prose.
- **Consistent direction.** Pick `TD` (top-down) or `LR` (left-right) per diagram and stick
  with it. LR reads better for pipelines; TD reads better for hierarchies.
- **Color only to signal.** Use `style` to highlight the happy path, error path, or the
  symbol the user asked about. Don't decorate.
- **Test it renders.** Mermaid is picky about special chars in labels — wrap tricky labels in
  quotes: `["has space, comma: x"]`.

---

## Templates with worked examples

### 1. Flowchart — control / data flow

```mermaid
flowchart TD
    A([Request in]) --> B{Valid?}
    B -- no --> E[400 Bad Request]
    B -- yes --> C[Parse body]
    C --> D[Charge card]
    D --> F{Success?}
    F -- yes --> G([200 OK])
    F -- no --> E
    style E fill:#fdd,stroke:#c00
    style G fill:#dfd,stroke:#0a0
```

Use `([rounded])` for start/end, `{}` for decisions, `[]` for actions. Color error and success
terminals so the reader's eye lands on outcomes.

### 2. Sequence diagram — actor/service interaction

```mermaid
sequenceDiagram
    participant U as User
    participant API as API server
    participant DB as Postgres
    U->>API: POST /orders {items}
    API->>DB: INSERT INTO orders
    DB-->>API: order_id=42
    API->>API: enqueue payment job
    API-->>U: 201 Created {order_id}
    Note over API,DB: async: payment worker runs later
```

- `->>` solid arrow with arrowhead = request. `-->>` dashed = response.
- `Note over X,Y` for commentary spanning participants.
- For long flows, group with `rect rgb(240,240,240) ... end`.

### 3. Class diagram — type hierarchy

```mermaid
classDiagram
    class Animal {
      +String name
      +int age
      +makeSound() String
    }
    class Dog {
      +fetch()
    }
    class Cat {
      +purr()
    }
    Animal <|-- Dog
    Animal <|-- Cat
    class Owner {
      +String name
      +feed(Animal)
    }
    Owner "1" o-- "0..*" Animal : owns
```

`<|--` = inheritance. `*--` / `o--` = composition / aggregation. Label multiplicities on the
relation: `"1" o-- "0..*"`.

### 4. State diagram — object lifecycle

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Review: submit()
    Review --> Approved: approve()
    Review --> Draft: request_changes()
    Approved --> Published: publish()
    Published --> [*]
    Draft --> [*]: delete()
```

Use `[*]` for start and end states. Name transitions with the triggering event:
`FromState --> ToState : event()`.

### 5. ER diagram — data model

```mermaid
erDiagram
    USER ||--o{ ORDER : places
    ORDER ||--|{ LINE_ITEM : contains
    ORDER ||--|| PAYMENT : settled_by
    USER {
        bigint id PK
        string email
        timestamp created_at
    }
    ORDER {
        bigint id PK
        bigint user_id FK
        string status
    }
```

`||--o{` one-to-many, `||--|{` one-to-many (mandatory), `||--||` one-to-one. `PK`/`FK` markers
inside entity blocks.

### 6. C4-style architecture — modules & boundaries

```mermaid
flowchart LR
    subgraph Client
      Web[Web app]
      Mobile[Mobile app]
    end
    subgraph Services
      API[REST API]
      Worker[Job worker]
    end
    subgraph Data
      DB[(Postgres)]
      Queue[[Redis queue]]
    end
    Web --> API
    Mobile --> API
    API --> DB
    API --> Queue
    Worker --> Queue
    Worker --> DB
```

- Use `subgraph` per bounded context. Name them after real modules/services.
- Cylinders `[(...)]` for datastores, `[[...]]` for queues/brokers, `[...]` for services.
- Arrows = dependency direction. If you find a cycle, call it out in prose — it's usually a smell.

### 7. Call graph (Deep tier only)

```mermaid
flowchart LR
    handleRequest --> validateInput
    handleRequest --> parseBody
    handleRequest --> chargeCard
    chargeCard --> callStripe
    chargeCard --> writeAudit
    parseBody --> JSON.parse
    style handleRequest fill:#fef,stroke:#909
```

Arrows mean "calls". Highlight the entry point or the hot path with `style`. For large graphs,
render two views: incoming edges (who calls X) and outgoing edges (what X calls).

---

## Readability checklist before you ship a diagram

- [ ] Every node label is a real name from the code (no invented symbols).
- [ ] ≤12 nodes. If more, split.
- [ ] One direction (TD or LR) consistently.
- [ ] Error/success paths colored if a flowchart.
- [ ] Tricky labels (spaces, commas, colons) quoted.
- [ ] Renders in GitHub's Mermaid renderer (no exotic syntax).
