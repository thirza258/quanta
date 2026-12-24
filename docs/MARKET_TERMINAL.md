# Market terminal (simulated)

`/simulator/terminal` is a dense, terminal-style screen over a simulated energy and shipping market. It shows:
- quotes for crude, products, gas, freight, FX and rates;
- a crude chart and the futures curve;
- tankers moving along shipping lanes through chokepoints;
- freight rates, headlines, and a desk chat that answers commands.

It follows the labs PRD's design direction (§11.1): the information density and interaction patterns of professional workstations, in Quanta's own interface. It does not copy any vendor's screen, names or function codes.

**Everything on it is simulated** (PRD §12.3). Every price, vessel, event, headline and chat message is generated from one seed by a small PRNG whose state lives in the world. The instruments, ships and people are fictional. The banner says so, every panel title says so, and the desk itself says so in the chat. It is not market data and not investment advice.

## What it models

Source: `frontend/src/features/terminal/model/world.ts`. The geography is in `geo.ts`. One step is 15 simulated minutes, and the speed control runs 1, 4, 16 or 64 steps a second.

| Part | Model |
| --- | --- |
| Crude | Log mean reversion toward a fair price `75 · exp(0.12 · tightness)`. Tightness rises as simulated stocks fall below 430 million barrels and as disrupted chokepoints weigh on supply (Hormuz most). |
| North Sea crude | Crude times a premium that widens with Suez and Bab-el-Mandeb stress and with a Cape diversion |
| Products | Gasoline and diesel per gallon: crude / 42 times a mean-reverting crack; refinery outages lift a crack |
| Futures curve | `F(T) = S · exp((r + storage − y) · T)`, with storage 6% a year and a convenience yield `y` that rises as stocks fall. Tight markets are backwardated, full ones in contango. |
| Freight | Five routes revert toward a base rate raised by the share of their ships queued, by stress at their chokepoints, by the Cape detour and by Gulf storms |
| Vessels | 37 fictional tankers and LNG carriers sail eight lanes. Laden one way, in ballast back, with port calls in between. At a disrupted chokepoint a ship queues with probability equal to the severity, and waits about `4 + 60·s²` hours. |
| Events | Every 6 to 18 simulated hours, one of:<br>- chokepoint congestion;<br>- a weekly stocks report;<br>- a refinery outage;<br>- a producer-group supply signal;<br>- a Gulf storm;<br>- a security advisory that sends new Suez-route cargoes round the Cape.<br>Each moves the market it touches and posts a headline and desk messages. |
| FX and rates | The rupiah weakens slightly as simulated crude rises; the 10-year yield mean-reverts |

## Using it

- **Function bar.** Type a function and press Enter to jump to its panel: `CRUDE`, `CURVE`, `LANES`, `CHOKE`, `FREIGHT`, `CHAT`, `NEWS`, `QUOTES`, or `HELP`.
- **Desk chat.** Type a message, or one of these commands:
  - `/help`;
  - `/quote CRUDE`;
  - `/curve`;
  - `/choke hormuz`;
  - `/lane meg-asia`;
  - `/speed 16`;
  - `/pause` and `/resume`;
  - `/clear`.

  Messages that mention crude, freight, risk or FX get a reply from the desk member who covers it. The replies are canned and deterministic: there is no AI and no network call.
- **Controls.** Pause, resume, change the speed, or reset to another seed. The same seed always gives the same session.

## Tests

`frontend/src/features/terminal/model/world.test.ts` checks:
- the same seed gives the same world, and another seed a different one;
- prices stay positive and finite over three simulated weeks;
- the curve is backwardated at low stocks and in contango at high ones;
- a disrupted chokepoint queues ships and lifts the freight and crude routed through it;
- vessels stay on their lanes;
- the chat commands work;
- distances and interpolation along lanes are correct.
