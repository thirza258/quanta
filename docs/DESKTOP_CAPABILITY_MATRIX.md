# Quanta platform capability matrix

`✓` fully supported · `△` partially supported / requires server · `✕` unavailable offline

| Feature | Web | Desktop | Desktop offline |
| --- | --- | --- | --- |
| Account, session | ✓ | ✓ | △ cached profile/session; re-auth when expired |
| Curriculum catalog | ✓ | ✓ | ✓ downloaded catalog |
| Lessons and notes | ✓ | ✓ | ✓ |
| Exercise grading | ✓ | ✓ | △ queued for grading |
| Exams | ✓ | ✓ | △ queued for grading |
| Certificates | ✓ | ✓ | △ cached list + downloaded PDF; issuance/verification need server |
| Simulator charts | ✓ | ✓ | ✓ engine-generated chart; live account requires server |
| Paper orders / fills | ✓ | ✓ | ✕ server-authoritative |
| Strategy Lab backtests | ✓ | ✓ | ✓ native engine |
| Research registry | ✓ | ✓ | △ cached list/local experiments; runs need server |
| AI assistant | ✓ | ✓ | ✕ cloud request |
| Python execution | ✓ | ✓ | ✓ sandboxed local process |
| C/C++ build and run | ✓ | ✓ | ✓ compiler required |
| Projects / code editor | ✓ | ✓ | ✓ |
| Datasets (CSV/Parquet) | ✓ | ✓ | ✓ local library |
| Workspace sync | ✓ | ✓ | △ queued locally, explicit conflict review |
| Workspace backup/export | ✓ | ✓ | ✓ ZIP/JSON |
| Search | ✓ | ✓ | ✓ cached content |
| Notifications | — | ✓ | ✓ job/local notifications |
| Deep links / file associations | △ web routes | ✓ | ✓ |
| Multi-window | — | ✓ simulator/assistant | ✓ |
| Environment doctor | — | ✓ | ✓ local + server checks |
| Newsroom and event inspector | — | ✓ | △ reads the run's feed from the server |
| AI article generation | — | ✓ | ✓ with a local provider (Ollama); ✕ with a cloud provider |
| AI control centre | — | ✓ | ✓ settings, budget and cache are local |

## Notes on the AI layer

Article generation is off until it is turned on in the AI control centre, and
nothing in it can reach the trading engine. The simulation computes every price,
fill and account figure first; a model is only ever asked to expand a wire item
the engine has already written and scored, and any failure, timeout, budget
limit or rejected reply leaves the engine's own summary in place.

With a local provider the feature works with no network at all. With a cloud
provider the API key is held in the operating system's credential store, never
in settings, the artifact cache, an export, a backup or a log.

