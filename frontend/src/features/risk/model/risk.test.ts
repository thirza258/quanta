import { describe, expect, it } from "vitest";
import { histogramBins, lossBins, markTail, tailMass } from "./distribution";
import { amount, pct, signedPct, varDisplay } from "./format";
import { describeKey, formatKeyValue } from "./keys";
import { reportBody, defaultReportForm } from "./reportConfig";
import { scenarioBody, scenarioForm } from "./scenario";
import { escapeHtml, reportHtml } from "./export";
import { fitHeadline, sci } from "./fitted";
import type { FittedModel, RiskReport } from "./types";

describe("risk figures", () => {
  it("shows a fraction of NAV as a percentage, never as a zero", () => {
    expect(pct(0.010863)).toBe("1.09%");
    expect(pct(0.5, 0)).toBe("50%");
    expect(pct(-0.0025)).toBe("−0.25%");
    expect(pct(null)).toBe("—");
    expect(pct(Number.NaN)).toBe("—");
  });

  it("signs returns and P&L explicitly", () => {
    expect(signedPct(0.0123)).toBe("+1.23%");
    expect(signedPct(-0.17446)).toBe("−17.45%");
    expect(signedPct(0)).toBe("0.00%");
  });

  it("reads a positive VaR as a loss and a negative one as a gain", () => {
    // RISK_LAB.md: VaR and ES are positive when they are losses and never clipped.
    const loss = varDisplay(0.010863);
    expect(loss).toMatchObject({ text: "1.09%", kind: "loss" });
    expect(loss.title).toMatch(/loss of 1\.09% of NAV/i);
    const gain = varDisplay(-0.002);
    expect(gain.kind).toBe("gain");
    expect(gain.text).toBe("−0.20%");
    expect(gain.title).toMatch(/gain/i);
    expect(varDisplay(null)).toMatchObject({ text: "—", kind: "none" });
  });

  it("formats amounts in the base currency without cents", () => {
    expect(amount(17086.48, "USD")).toBe("$17,086");
    expect(amount(-274416.14, "USD")).toBe("−$274,416");
    expect(amount(null, "USD")).toBe("—");
    expect(amount(1500, "EUR")).toBe("€1,500");
  });
});

describe("distribution binning", () => {
  const edges = [-0.02, -0.01, 0, 0.01, 0.02];
  const counts = [1, 3, 4, 2];

  it("turns histogram edges and counts into bins with shares", () => {
    const bins = histogramBins(edges, counts);
    expect(bins).toHaveLength(4);
    expect(bins[0]).toEqual({
      from: -0.02,
      to: -0.01,
      mid: -0.015,
      count: 1,
      share: 0.1,
    });
    expect(bins.reduce((sum, bin) => sum + bin.share, 0)).toBeCloseTo(1, 12);
  });

  it("refuses edges that do not frame the counts", () => {
    expect(histogramBins([0, 1], [1, 2])).toEqual([]);
    expect(histogramBins([], [])).toEqual([]);
    expect(histogramBins([0, 1, 2], [0, 0])).toEqual([
      { from: 0, to: 1, mid: 0.5, count: 0, share: 0 },
      { from: 1, to: 2, mid: 1.5, count: 0, share: 0 },
    ]);
  });

  it("mirrors a return histogram into a loss histogram, L = −r", () => {
    const losses = lossBins(histogramBins(edges, counts));
    expect(losses.map((bin) => bin.mid)).toEqual([
      -0.015, -0.005, 0.005, 0.015,
    ]);
    // The worst return bin (-2% to -1%) is the largest loss bin (1% to 2%).
    expect(losses.at(-1)).toMatchObject({ from: 0.01, to: 0.02, count: 1 });
    expect(losses[0]).toMatchObject({ from: -0.02, to: -0.01, count: 2 });
  });

  it("marks the loss bins at or beyond the VaR and measures their mass", () => {
    const losses = lossBins(histogramBins(edges, counts));
    const marked = markTail(losses, 0.012);
    expect(marked.map((bin) => bin.tail)).toEqual([false, false, false, true]);
    // A bin that straddles the VaR counts as tail.
    expect(markTail(losses, 0.005).map((bin) => bin.tail)).toEqual([
      false,
      false,
      true,
      true,
    ]);
    // Losses of 0–1% (3 paths) and 1–2% (1 path), of 10.
    expect(tailMass(markTail(losses, 0.005))).toBeCloseTo(0.4, 12);
    expect(markTail(losses, null).every((bin) => !bin.tail)).toBe(true);
  });
});

describe("headline keys", () => {
  it("keeps the dotted confidence level whole", () => {
    expect(describeKey("historical.var.0.95")).toMatchObject({
      label: "Historical VaR 95%",
      kind: "loss",
    });
    expect(describeKey("cornish_fisher.es_amount.0.99")).toMatchObject({
      label: "Cornish–Fisher ES 99% (amount)",
      kind: "amount",
    });
    expect(describeKey("monte_carlo.var.0.975").label).toBe(
      "Monte Carlo VaR 97.5%",
    );
  });

  it("names the other headline figures", () => {
    expect(describeKey("monte_carlo.drawdown.mean")).toMatchObject({
      label: "Monte Carlo mean max drawdown",
      kind: "fraction",
    });
    expect(describeKey("monte_carlo.loss_probability").kind).toBe(
      "probability",
    );
    expect(describeKey("performance.sharpe")).toMatchObject({
      label: "Sharpe ratio",
      kind: "ratio",
    });
    expect(describeKey("scenario.return_on_nav").kind).toBe("signed");
    expect(describeKey("liquidity.lvar_amount.student_t.0.99")).toMatchObject({
      label: "LVaR Student t 99% (amount)",
      kind: "amount",
    });
    expect(describeKey("liquidity.adjusted_loss.0.95").label).toBe(
      "Liquidation-adjusted loss 95% (amount)",
    );
    expect(describeKey("liquidity.max_days_to_liquidate").kind).toBe("days");
    expect(describeKey("counterparty.cva_wrong_way").label).toBe(
      "CVA, wrong-way scenario",
    );
    // An unknown key is shown as it is rather than dropped.
    expect(describeKey("something.new")).toMatchObject({
      label: "something.new",
      kind: "number",
    });
  });

  it("formats each kind of figure", () => {
    expect(formatKeyValue("historical.var.0.95", 0.0109, "USD")).toBe("1.09%");
    expect(formatKeyValue("historical.var_amount.0.95", 17086.4, "USD")).toBe(
      "$17,086",
    );
    expect(formatKeyValue("performance.sharpe", 1.13877, "USD")).toBe("1.14");
    expect(formatKeyValue("exposure.leverage", 1.089, "USD")).toBe("1.09×");
    expect(formatKeyValue("liquidity.max_days_to_liquidate", 25, "USD")).toBe(
      "25.0 d",
    );
    expect(formatKeyValue("scenario.return_on_nav", -0.1745, "USD")).toBe(
      "−17.45%",
    );
    expect(formatKeyValue("performance.sharpe", null, "USD")).toBe("—");
  });
});

describe("scenario builder", () => {
  const severe = {
    id: "severe_liquidity_shock",
    scenario: {
      name: "Severe Liquidity Shock",
      kind: "hypothetical" as const,
      shocks: {
        equity_market: -0.25,
        volatility: 2,
        interest_rates_bps: 150,
        credit_spreads_bps: 300,
        market_liquidity: -0.6,
      },
      constraints: { max_participation_rate: 0.1, liquidation_horizon_days: 5 },
      dependencies: [
        { shock: "credit_spreads_bps", depends_on: "equity_market", note: "n" },
      ],
      source: "Quanta template: illustrative hypothetical magnitudes.",
      methodology: "",
      limitations: [],
    },
  };

  it("round-trips a template through the form, in display units", () => {
    const form = scenarioForm(severe);
    // Relative shocks are edited in percent, rates and spreads in bp.
    expect(form.shocks.equity_market).toBe("-25");
    expect(form.shocks.interest_rates_bps).toBe("150");
    expect(form.shocks.volatility).toBe("2");
    expect(form.constraints.max_participation_rate).toBe("10");
    const { body, errors } = scenarioBody(form);
    expect(errors).toEqual({});
    expect(body).toEqual({
      ...severe.scenario,
      constraints: severe.scenario.constraints,
    });
  });

  it("converts currency shocks and leaves out blank fields", () => {
    const form = scenarioForm(null);
    form.name = "EUR down";
    form.fx = [
      { currency: "eur", change: "-10" },
      { currency: "", change: "" },
    ];
    const { body, errors } = scenarioBody(form);
    expect(errors).toEqual({});
    expect(body?.shocks).toEqual({ fx: { EUR: -0.1 } });
    expect(body?.constraints).toBeNull();
    expect(body?.kind).toBe("hypothetical");
  });

  it("refuses what the API would refuse, field by field", () => {
    const form = scenarioForm(null);
    expect(scenarioBody(form).errors.shocks).toMatch(/at least one shock/i);
    form.name = "Bad";
    form.shocks.equity_market = "-150";
    form.shocks.volatility = "0";
    form.shocks.correlation = "1.5";
    form.shocks.market_liquidity = "-50";
    form.constraints.adv_multiplier = "0.5";
    form.constraints.liquidation_horizon_days = "2.5";
    const { body, errors } = scenarioBody(form);
    expect(body).toBeNull();
    expect(errors.equity_market).toMatch(/−100/);
    expect(errors.volatility).toMatch(/above 0/);
    expect(errors.correlation).toBeDefined();
    expect(errors.adv_multiplier).toMatch(/market liquidity/i);
    expect(errors.liquidation_horizon_days).toMatch(/whole/i);
  });
});

describe("report configuration", () => {
  it("sends the API defaults unless they are changed", () => {
    const { body, errors } = reportBody(defaultReportForm(), "p1", "");
    expect(errors).toEqual({});
    expect(body).toEqual({
      portfolio_id: "p1",
      config: {
        confidence: [0.95, 0.99],
        horizon_days: 1,
        methods: [
          "historical",
          "parametric",
          "cornish_fisher",
          "student_t",
          "monte_carlo",
        ],
        monte_carlo: { model: "normal", simulations: 5000 },
        limits: { loss: null, drawdown: null },
        seed: 7,
      },
    });
  });

  it("adds the scenario, limits and M12 sections that are asked for", () => {
    const form = defaultReportForm();
    form.limitLoss = "5";
    form.limitDrawdown = "10";
    form.factors = true;
    form.liquidity = true;
    form.counterparty = true;
    form.confidence = "0.99, 0.95, 0.99";
    const { body } = reportBody(form, "p1", "s1");
    expect(body?.scenario_id).toBe("s1");
    expect(body?.config.confidence).toEqual([0.95, 0.99]);
    expect(body?.config.limits).toEqual({ loss: 0.05, drawdown: 0.1 });
    expect(body?.config.factors).toEqual({});
    expect(body?.config.liquidity).toEqual({ fixture: true });
    expect(body?.config.counterparty).toEqual({ fixture: true });
  });

  it("links a research run without touching the configuration", () => {
    const form = defaultReportForm();
    form.runId = "run-1";
    const linked = reportBody(form, "p1", "").body!;
    const plain = reportBody(defaultReportForm(), "p1", "").body!;
    expect(linked.run_id).toBe("run-1");
    expect(linked.config).toEqual(plain.config);
    expect("run_id" in plain).toBe(false);
  });

  it("sends a correlation override only for the models that take one", () => {
    const form = defaultReportForm();
    expect(form.correlation).toBe("sample");
    form.correlation = "override";
    form.rho = "0.3";
    expect(reportBody(form, "p1", "").body?.config.monte_carlo).toEqual({
      model: "normal",
      simulations: 5000,
      correlation: 0.3,
    });
    form.model = "student_t";
    expect(reportBody(form, "p1", "").body?.config.monte_carlo).toMatchObject({
      correlation: 0.3,
    });
    // The bootstrap models resample whole rows: they keep the sample correlation.
    form.model = "bootstrap";
    expect(reportBody(form, "p1", "").errors.rho).toMatch(
      /normal or Student t/,
    );
    form.model = "normal";
    form.rho = "1.5";
    expect(reportBody(form, "p1", "").errors.rho).toMatch(/−1 to 1/);
    // Three assets need rho >= -1/2.
    form.rho = "-0.6";
    expect(reportBody(form, "p1", "", 3).errors.rho).toMatch(/−0\.5/);
    form.rho = "-0.5";
    expect(
      reportBody(form, "p1", "", 3).body?.config.monte_carlo,
    ).toMatchObject({ correlation: -0.5 });
    form.correlation = "sample";
    form.rho = "nonsense";
    expect(reportBody(form, "p1", "").body?.config.monte_carlo).toEqual({
      model: "normal",
      simulations: 5000,
    });
  });

  it("takes the liquidity book from a stored simulation when asked", () => {
    const form = defaultReportForm();
    form.liquidity = true;
    form.bookSource = "simulation";
    form.simulationId = "sim-1";
    form.bookPositions = ["SYN-EQ-GROWTH"];
    expect(reportBody(form, "p1", "").body?.config.liquidity).toEqual({
      fixture: true,
      simulation: { simulation_id: "sim-1", positions: ["SYN-EQ-GROWTH"] },
    });
    form.snapshot = "12";
    expect(reportBody(form, "p1", "").body?.config.liquidity).toEqual({
      fixture: true,
      simulation: {
        simulation_id: "sim-1",
        positions: ["SYN-EQ-GROWTH"],
        snapshot: 12,
      },
    });
    form.snapshot = "-1";
    form.simulationId = "";
    form.bookPositions = [];
    expect(Object.keys(reportBody(form, "p1", "").errors).sort()).toEqual([
      "bookPositions",
      "simulationId",
      "snapshot",
    ]);
    // Without the liquidity section, the book source is not sent.
    form.liquidity = false;
    const { body } = reportBody(form, "p1", "");
    expect(body?.config.liquidity).toBeUndefined();
  });

  it("offers the fitted models and sends a jump threshold only to the jump model", () => {
    const form = defaultReportForm();
    form.model = "garch";
    expect(reportBody(form, "p1", "").body?.config.monte_carlo).toEqual({
      model: "garch",
      simulations: 5000,
    });
    // Every fitted model takes a correlation override.
    form.correlation = "override";
    form.rho = "0.4";
    for (const model of [
      "garch",
      "regime_switching",
      "jump_diffusion",
      "gaussian_copula",
      "t_copula",
    ]) {
      form.model = model;
      const { body, errors } = reportBody(form, "p1", "");
      expect(errors).toEqual({});
      expect(body?.config.monte_carlo).toMatchObject({
        model,
        correlation: 0.4,
      });
    }
    form.correlation = "sample";
    form.model = "jump_diffusion";
    form.jumpThreshold = "3.5";
    expect(reportBody(form, "p1", "").body?.config.monte_carlo).toEqual({
      model: "jump_diffusion",
      simulations: 5000,
      jump_threshold: 3.5,
    });
    form.jumpThreshold = "9";
    expect(reportBody(form, "p1", "").errors.jumpThreshold).toMatch(
      /2\.5 to 8/,
    );
    // Another model ignores a threshold left in the form.
    form.model = "t_copula";
    expect(reportBody(form, "p1", "").body?.config.monte_carlo).toEqual({
      model: "t_copula",
      simulations: 5000,
    });
  });

  it("adds a funding spread to the counterparty section for the simplified FVA", () => {
    const form = defaultReportForm();
    form.fundingSpread = "50";
    expect(
      reportBody(form, "p1", "").body?.config.counterparty,
    ).toBeUndefined();
    form.counterparty = true;
    expect(reportBody(form, "p1", "").body?.config.counterparty).toEqual({
      fixture: true,
      funding: { spread_bps: 50 },
    });
    form.fundingSpread = "";
    expect(reportBody(form, "p1", "").body?.config.counterparty).toEqual({
      fixture: true,
    });
    form.fundingSpread = "-5";
    expect(reportBody(form, "p1", "").errors.fundingSpread).toMatch(
      /0 to 2,000/,
    );
  });

  it("refuses settings outside the API's limits", () => {
    const form = defaultReportForm();
    form.confidence = "0.5";
    form.horizon = "300";
    form.simulations = "50";
    form.seed = "-1";
    form.methods = [];
    const { body, errors } = reportBody(form, "p1", "");
    expect(body).toBeNull();
    expect(Object.keys(errors).sort()).toEqual([
      "confidence",
      "horizon",
      "methods",
      "seed",
      "simulations",
    ]);
  });
});

describe("fitted models", () => {
  const garch = {
    model: "garch",
    label: "GARCH(1,1) volatility with constant conditional correlation",
    observations: 756,
    estimator: "Gaussian ML",
    parameters: {
      positions: [
        { position: "A", persistence: 0.91 },
        { position: "B", persistence: 0.975 },
      ],
      correlation: { kind: "ccc", matrix: [[1]] },
      stationarity_margin: 1e-4,
    },
    simulation: "",
    correlation_override: null,
    assumptions: [],
    limitations: [],
    references: [],
  } as unknown as FittedModel;

  it("sums up each fit in one line", () => {
    expect(fitHeadline(garch)).toBe("α + β from 0.910 to 0.975");
    const flat = { position: "C", persistence: 0, constant_variance: true };
    const withFlat = {
      ...garch,
      parameters: {
        ...(garch.parameters as object),
        positions: [
          ...(garch.parameters as { positions: object[] }).positions,
          flat,
        ],
      },
    } as unknown as FittedModel;
    expect(fitHeadline(withFlat)).toBe(
      "α + β from 0.910 to 0.975 · 1 constant-variance",
    );
    expect(
      fitHeadline({
        ...garch,
        parameters: { ...(garch.parameters as object), positions: [flat] },
      } as unknown as FittedModel),
    ).toBe("No volatility clustering: constant variance");
    expect(
      fitHeadline({
        ...garch,
        model: "regime_switching",
        parameters: {
          transition_matrix: [
            [0.98, 0.02],
            [0.05, 0.95],
          ],
        },
      } as unknown as FittedModel),
    ).toBe("P(stay calm) 0.980 · P(stay turbulent) 0.950");
    expect(
      fitHeadline({
        ...garch,
        model: "jump_diffusion",
        parameters: {
          threshold: 4,
          positions: [{ jumps_detected: 2 }, { jumps_detected: 0 }],
        },
      } as unknown as FittedModel),
    ).toBe("2 jumps above 4.0 robust sd");
    expect(
      fitHeadline({
        ...garch,
        model: "t_copula",
        parameters: { family: "t", nu: 100, nu_at_bound: true },
      } as unknown as FittedModel),
    ).toBe("ν = 100.00 (at a bound)");
    expect(fitHeadline(null)).toBe("");
  });

  it("writes small parameters in scientific notation with a true minus", () => {
    expect(sci(2.1e-6)).toBe("2.10e−6");
    expect(sci(null)).toBe("—");
  });

  it("names a fitted model in the printable report", () => {
    const html = reportHtml({
      id: "r2",
      portfolio_id: "p1",
      config: { confidence: [0.95], horizon_days: 1, methods: ["monte_carlo"] },
      results: {
        portfolio: {
          nav: 1,
          base_currency: "USD",
          exposures: {},
          positions: [],
        },
        var: { horizon: 1, methods: {} },
        monte_carlo: {
          status: "computed",
          model: "garch",
          simulations: 500,
          seed: 7,
          correlation: null,
          risk: [],
          fit: garch,
        },
      },
      methodology: {},
      provenance: {},
    } as unknown as RiskReport);
    expect(html).toContain(
      "garch model (GARCH(1,1) volatility with constant conditional correlation, fitted to 756 periods; α + β from 0.910 to 0.975)",
    );
  });
});

describe("printable report", () => {
  const report = {
    id: "r1",
    portfolio_id: "p1",
    scenario_id: null,
    config_sha256: "abc123",
    seed: 7,
    created_at: "2026-12-10T10:13:25Z",
    nature: "simulated_hypothetical",
    disclaimer: "Simulated and hypothetical results. Not actual performance.",
    synthetic: true,
    label: "Synthetic portfolio <b>made up</b>",
    config: { confidence: [0.95], horizon_days: 1, methods: ["historical"] },
    results: {
      portfolio: {
        nav: 1000,
        base_currency: "USD",
        exposures: {},
        positions: [],
      },
      var: {
        horizon: 1,
        methods: {
          historical: {
            status: "computed",
            risk: [
              {
                confidence: 0.95,
                var: 0.0109,
                es: 0.0142,
                var_amount: 10.9,
                es_amount: 14.2,
              },
            ],
          },
        },
      },
      warnings: ["Heads <up>"],
    },
    methodology: {
      engine: "quanta-risk/m12.1",
      limitations: ["Linear instruments only."],
      methods: { historical: "Counting rule" },
    },
    provenance: {
      portfolio: { id: "p1", name: "<script>alert(1)</script>" },
      config_sha256: "abc123",
      seed: 7,
      engine: "quanta-risk/m12.1",
      code_revision: "b8bfdb5",
    },
  } as unknown as RiskReport;

  it("escapes every string", () => {
    expect(escapeHtml(`<a href="x">'&'</a>`)).toBe(
      "&lt;a href=&quot;x&quot;&gt;&#39;&amp;&#39;&lt;/a&gt;",
    );
    const html = reportHtml(report);
    expect(html).not.toContain("<script>alert(1)</script>");
    expect(html).toContain("&lt;script&gt;alert(1)&lt;/script&gt;");
    expect(html).not.toContain("<b>made up</b>");
  });

  it("carries the label, methodology and provenance", () => {
    const html = reportHtml(report);
    expect(html.startsWith("<!DOCTYPE html>")).toBe(true);
    expect(html).toContain("Simulated / hypothetical — not actual performance");
    expect(html).toContain(report.disclaimer);
    expect(html).toContain("Methodology");
    expect(html).toContain("Counting rule");
    expect(html).toContain("Linear instruments only.");
    expect(html).toContain("Provenance");
    expect(html).toContain("abc123");
    expect(html).toContain("b8bfdb5");
    expect(html).toContain("1.09%");
    expect(html).toContain("Heads &lt;up&gt;");
    expect(html).toContain("Not linked to a research run");
  });

  it("names the linked run, the artifact, the correlation and a simulated book", () => {
    const linked = {
      ...report,
      run: {
        id: "run-1",
        number: 2,
        experiment_id: "e1",
        experiment_title: "Momentum <v2>",
        status: "completed",
      },
      artifact: {
        id: "a1b2c3d4e5",
        kind: "risk_report",
        sha256: "f".repeat(64),
        size: 10,
        media_type: "application/json",
        storage_ref: "riskreport:r1",
      },
      results: {
        ...report.results,
        monte_carlo: {
          status: "computed",
          model: "normal",
          simulations: 500,
          seed: 7,
          correlation: 0.3,
          loss_probability: 0.4,
          ruin_probability: 0,
          drawdown: { mean: 0.01, quantiles: {} },
        },
        liquidity: {
          status: "computed",
          label: "Owner inputs.",
          inputs: {
            source: "owner",
            label: "Owner inputs.",
            simulation: {
              simulation_id: "sim-12345678",
              seed: 5,
              positions: ["SIM"],
              snapshot: {
                index: 69,
                time_ms: 69000,
                phase: "continuous",
                selected: "last usable",
              },
              spread: 0.0006,
              spread_snapshots: 60,
              simulated: true,
            },
          },
        },
      },
    } as unknown as RiskReport;
    const html = reportHtml(linked);
    expect(html).toContain("Run 2 of “Momentum &lt;v2&gt;”");
    expect(html).toContain("a1b2c3d4");
    expect(html).toContain("ρ = 0.30");
    expect(html).toContain("simulation sim-1234");
    expect(html).toContain("snapshot 69");
  });
});
