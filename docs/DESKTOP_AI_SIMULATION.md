# AI in the desktop simulator

This describes the AI layer added to the native C++20/Qt 6 desktop application:
what it does, what it is structurally prevented from doing, and which parts of
the AI-simulator product brief are implemented against which are deferred.

The brief itself is not in this repository. Where a requirement is numbered
below it is numbered as the brief numbers it, but each one is also stated in
full so this document stands on its own.

## 1. The rule the design is built around

> AI must never directly control the financial ledger. (§2.1, §78)

The chain is one-directional:

```
market state → event engine → news → market impact model → price and volume
             → order execution → portfolio
```

Everything in that chain is computed by the existing engine and the server. A
language model sits beside it, not inside it. It is handed an event the engine
has already generated, already scored for sentiment and impact, and already
applied to prices, and it is asked for prose. It is never asked what an event
should do to a price, and there is no code path by which its answer could.

Three consequences follow, and all three are load-bearing:

* A seeded run produces identical prices whether AI is on or off. The
  look-ahead tests depend on that purity.
* Every failure is harmless. A timeout, a refusal, a malformed reply, an
  exhausted budget or a rejected validation all end the same way: the engine's
  own headline and summary are displayed, and the reader is told why.
* Nothing generated is ever parsed as a command. Generated text is treated as
  untrusted input throughout (§63): it is escaped before it reaches a rich-text
  widget, and it never reaches a shell, SQL, Python, C++, the filesystem or an
  outbound request.

## 2. What was built

### `desktop/src/ai/` — the provider layer

| File | Responsibility |
| --- | --- |
| `AiTypes.h` | Provider config, usage and cost, generation request/result, provenance, sharing level, origin. |
| `AiJson.*` | Hardening of model replies: strips reasoning blocks and code fences, parses strictly, hashes the canonical input. |
| `AiProvider.*` | HTTP request/reply value types, the `Transport` seam, the async network transport, and a deterministic mock provider. |
| `AiProviders.*` | An OpenAI-compatible provider and an Ollama provider, each with its own wire format, usage accounting and model listing. |
| `NewsNarrative.*` | The event type, the prompt, the schema, the information-quality rule, and the validator. |
| `AiCache.*` | A local SQLite store of generated artifacts, request counts and spend. |
| `AiService.*` | The orchestrator: cache, budget, provider, parse, validate, fall back. |

`Transport` is an abstract seam, so the whole layer is exercised offline with a
scripted fake transport. `desktop/tests/unit/test_ai.cpp` holds 20 such cases
and makes no network request.

### Structured output

The OpenAI-compatible provider asks for `response_format: {"type":"json_object"}`
rather than a strict JSON schema, because schema support varies across the
third-party servers that speak this protocol. The Ollama provider passes the
schema object in its top-level `format` field, which it does support. Either
way the reply goes through the same strict parse and the same validator, so a
provider that ignores the request is caught rather than trusted.

### The validator

A reply is rejected, and the engine's text shown instead, if the article is
missing, shorter than 120 characters or longer than 1800; if there are more
than four key points; if it names a ticker that is not in this run's universe;
if it contains any figure that was not supplied to it; if it names a real news
organisation; or if its tone contradicts the sentiment the engine assigned.

This is what makes it safe to display generated text at all. The model is not
trusted to stay inside the simulation — it is checked, and when the check
fails nothing is lost, because the correct text already existed.

### Information quality

Quality is derived from the event's own source (a filing is official because it
is a filing), not asked of the model and not rated by it (§11).

### Provenance

Every generated article records provider, model, prompt version, a hash of its
canonical input, the temperature and the time (§36). The cache is keyed on the
same tuple, so changing the prompt invalidates the cache, which is the intent:
a changed prompt is a different artifact.

### Secrets

The API key lives in the operating system credential store and nowhere else. It
is read into a local for the length of one request. It is never written to
SQLite, to JSON configuration, to logs, to an export or to a workspace backup
(§6). As a second line of defence the logger redacts a credential that reaches
a message anyway: a labelled one (`api_key=`, `Authorization: Bearer …`), and an
unlabelled key carrying the `sk-` prefix. A provider whose keys have no
recognisable form is not covered by that second line, which is why the first one
— never writing the key down — is the one the design relies on.

### Privacy

The default data-sharing level is Minimal (§65): only the wire item being
expanded leaves the machine. Account, positions, orders, cash and prices are
never sent at any level — no code path transmits them.

### Budget

Three independent limits apply: cost per simulation, requests per hour, and
generated items per session. The first to bind disables generation, says so,
and falls back. With a local provider the cost limit never binds.

### `desktop/src/ui/` — the pages

* **Newsroom** (`NewsroomPage`) — the run's released headlines with filters for
  symbol, sector, tone, impact and source; a reading pane; and an event
  inspector showing the engine's own numbers (scope, category, information
  quality, sentiment, impact tier, modelled move in basis points) alongside the
  article's origin. A generated article carries its provider, model and prompt
  version for as long as it is on screen (§44, §45). The page takes its own
  news read so it cannot disturb the trading desk's.
* **AI control centre** (`AiControlCenterPage`) — provider, endpoint, model
  detection, key storage, temperature and token ceiling; usage, cost rates and
  the three budget limits; the data-sharing level with a plain description of
  what each one sends; and a diagnostics probe that runs one event through the
  whole path, validator included.

### The clock

The simulator toolbar now has a "Next event" jump and checkboxes for pausing on
high-impact news and at earnings (§51). These map onto stop reasons the advance
endpoint already accepted but the desktop never sent. They are disabled unless
a position is open or an order is working, because the server schedules those
stops only for symbols the learner is exposed to.

## 3. What is deferred, and why

Each of these needs server work, because the server is authoritative for
anything that touches prices or the ledger. Implementing them in the desktop
alone would either break seeded determinism or move the authority to the
client, and both are excluded by §2.1.

| Deferred | What it needs |
| --- | --- |
| AI-generated events that move prices | The event must exist in the server's newsroom before the price series is generated, or the series stops being a pure function of the seed. |
| Scenario generation | Same: a scenario is a seed-level input. |
| Agents and tournaments | Server-side participants with their own ledgers. |
| Analyst accuracy tracking | Server-side storage of a forecast and of the outcome it is scored against. |
| A backend AI worker | Shared generation, shared cache, shared budget across clients. |

## 4. Hidden reasoning

Raw hidden chain-of-thought is never displayed and never stored (§45). Reasoning
blocks that models such as Qwen and DeepSeek-R1 emit through Ollama are stripped
in `AiJson::stripThinking()` before the reply is parsed, so they do not reach
the cache, the log or the screen.

## 5. Financial statements

Revenue, EPS, debt, cash and share count come from the simulation's financial
model. No AI path writes them (§40). The narrative schema has no field for a
figure of any kind, and the validator rejects any number that was not supplied.

## 6. Testing

```
cmake --build desktop/build -j8
ctest --test-dir desktop/build --output-on-failure
```

Two suites run: the existing core tests and `quanta_desktop_ai_tests`. The AI
suite covers reply hardening, both wire formats, usage parsing, model listing,
every validator rejection, the deterministic path when AI is off, a cache hit
making no request, budget exhaustion disabling generation, a timeout falling
back, and the logger redacting a key. None of it touches the network.
