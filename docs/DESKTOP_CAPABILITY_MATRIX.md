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
