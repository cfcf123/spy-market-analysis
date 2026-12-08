# Task B — SPY 1–3 Trading-Day Short-Term Analysis Specification

- Specification version: 1.1
- Last confirmed: 2026-12-08 (Singapore time)
- Canonical repository: https://github.com/cfcf123/spy-market-analysis
- Trigger phrase in ChatGPT: **执行一次任务B**
- Status: active; manual-only; research/decision support, not automated execution

## 1. Non-negotiable boundaries

1. Task B is an independent SPY project. Never edit, import, share mutable state with, or otherwise change Task A.
2. Underlying: SPY (SPDR S&P 500 ETF Trust).
3. Primary holding horizon: 1–3 US trading sessions. No routine multi-week or long-term investment analysis.
4. Do not analyze dividends, dividend yield, dividend reinvestment, or dividend-adjusted total return.
5. Manual analysis only. No broker connection, order placement, automatic position management, cron, scheduled runs, polling loop, or watchdog.
6. Main execution context is the US regular session. Premarket, after-hours, holidays, and closed sessions are observation-only.
7. Short setups are observation-only unless the user explicitly confirms that the account has actual short-selling permission.
8. Never fabricate a live quote, candle, event time, source, news item, or execution status. A stale/absent quote must not be described as a live price.
9. Keep strategy direction evidence separate from setup-priority weights. Neither is a win probability, position size, nor fill probability.
10. Do not change strategy parameters merely to improve historical statistics. Preserve baselines and disclose sample size and limitations.

## 2. Data and time handling

- Intraday priority source: Massive Stocks REST aggregates for SPY 15-minute and 1-hour bars when `MASSIVE_API_KEY` is configured and the endpoint returns usable data; Yahoo Finance remains the automatic fallback. Daily/weekly/monthly context remains on Yahoo to preserve existing session semantics. The optional Massive last-trade endpoint is used for the reference quote only when entitled and its timestamp passes the existing 300-second freshness gate; otherwise Yahoo's quote is tried. Provider `OK`/`DELAYED` status and observed timestamps must be preserved. Never assume an account tier is real-time: Stocks Basic is end-of-day, Starter/Developer are 15-minute delayed, and real-time access requires the appropriate Stocks tier and exchange agreements.
- Primary technical frames: completed 15-minute and 1-hour regular-session candles. Daily candles provide broader context; weekly/monthly are not allowed to dominate a 1–3 day decision.
- Technical levels use unadjusted OHLC. Do not mix adjusted close into price structure.
- Cross-market context: QQQ, VIX, US10Y proxy (^TNX), and DXY proxy (DX-Y.NYB), clearly labeled as completed-session background, not executable live quotes.
- Respect XNYS regular sessions, holidays, early closes, and daylight-saving changes. All report event times and analysis timestamps must be in Singapore time (UTC+8).
- If the current quote is not fresh (current execution gate is 300 seconds), or the market is not in regular session, set execution state to observe-only. Massive entitlement failures, delayed/stale quotes, and unavailable endpoints must fall back without weakening this gate. If 15m/1h candles are stale, exclude them from technical scoring.
- When intraday data are unavailable, daily data may be used only for explicitly labeled reference/observation levels; never imply that such levels are ready for immediate execution. Prefer no trade over false precision.

## 3. Four required setup families

Every run must evaluate and explicitly report all four:

1. Left-side pullback long (左侧回踩做多)
2. Right-side breakout long (右侧突破做多)
3. Left-side rebound short (左侧反弹做空)
4. Right-side breakdown short (右侧跌破做空)

For each available setup, show:
- Entry zone (not a single unjustified point)
- Confirmation/trigger condition and timeframe
- Stop loss and invalidation condition
- TP1 and TP2
- Worst-fill reward/risk for TP1 and TP2
- Whether it passes the TP1 minimum reward/risk gate
- Relative setup score/priority and execution permission

TP1 must provide at least 1.0R when calculated from the worst fill in the entire entry zone. If it does not, the setup is not priority-eligible. Do not force a setup to exist: unavailable/invalid setups must say why. If no eligible setup exists, the conclusion is observe/wait.

Backtest conventions currently implemented:
- Left-side signal: completed daily reversal confirmation, enter next session open.
- Right-side signal: breakout/breakdown close, then retest/rejection within two sessions, enter next session open.
- TP1 baseline 1.2R.
- If stop and target are both touched in the same daily bar, assume stop first.
- Maximum holding period: three trading sessions, with time exit.
- Current baseline cost assumption: 2 bps per side; validation also compares 1/2/5/10 bps per side.
- Historical results are diagnostics, not forecasts. Fewer than 30 trades is low_sample. Walk-forward and holdout weakness must be stated; do not declare an edge based only on full-sample results.

## 4. Direction weights and setup weights

- Report bullish / bearish / neutral evidence percentages separately.
- Report the four setup-family relative priority percentages separately, and only allocate them among eligible setups.
- Clearly state that these percentages are not win rates, position sizing, or execution probabilities.
- No eligible setup means no artificial 100% allocation; report N/A / no eligible setup.
- Never let a high directional score override stale data, an invalid entry/stop/target geometry, a failed TP1 >= 1R gate, or a macro-event risk gate.

## 5. Strengthened news and catalyst workflow

### Required coverage
Search the latest 72 hours and include upcoming catalysts over the next three calendar days, with event times converted to Singapore time:
- SPY / S&P 500 index-level developments and market-wide risk events
- Federal Reserve, FOMC, Fed speakers, rates and Treasury yields
- US inflation, employment, GDP, retail sales, trade and other market-moving macro releases
- Large SPY constituents and sector leaders (especially mega-cap technology and semiconductor names), earnings, guidance, material filings and company announcements
- Fiscal, tax, tariff, trade, regulatory and government-policy changes
- Geopolitical events, energy/oil shocks, banking, credit and liquidity stress

### Source hierarchy and verification
1. Primary sources first where applicable: Federal Reserve, BLS, BEA, US Treasury, SEC filings, and company investor-relations releases.
2. Reputable reporting for context and speed: Reuters, AP, Bloomberg, Financial Times, WSJ, CNBC, MarketWatch and other established outlets.
3. Aggregators (including Google News RSS) are discovery tools only, not proof. Headlines/snippets must not be upgraded to confirmed facts without checking the linked publisher or primary source.
4. Deduplicate repeated syndications and distinguish original publication time from later update time whenever available.
5. Label each item as confirmed / reported but not independently confirmed / unverified, and classify potential SPY impact as bullish / bearish / mixed / unclear with a short causal explanation. Do not infer direction from keyword impact labels alone.
6. Separate fact, consensus/expectation, analyst opinion, and rumor. Never present market consensus as an announced result.
7. If any source fails, show source status and continue with other available sources. "No results" or source failure never means "no important news".
8. If automated RSS discovery is unavailable or poor-quality, supplement the live Task B run with manual web search of primary sources and reputable news. Clearly label the supplementary search separately from the automated collector.

### Current implementation status (do not overstate)
- Implemented: Google News RSS discovery over five broad query families, 72-hour window, publisher/title/snippet/URL/time capture, SGT conversion, duplicate removal, and keyword-based low/medium/high triage.
- Implemented: official BLS, BEA and Federal Reserve calendar adapters, with a three-day report window and date-only precision when the source does not publish a clock time.
- Not yet complete: independent multi-publisher RSS/source adapters, automatic primary-source corroboration, constituent-level event coverage, robust source reputation scoring, and bullish/bearish/mixed causal classification.
- Therefore a manual live web-search supplement is required when the RSS collector fails, returns too few items, or is dominated by duplicates/noisy sources. Report the limitation plainly.

## 6. Macro-event risk rules

- Scan the next 24 hours carefully and include all confirmed market-moving events within the next three days.
- Use Singapore time (UTC+8) in the report.
- Give exact clock times only when the official source publishes them. For date-only FOMC windows, do not invent a 14:00 ET time; if a separate official announcement specifies the release time, cite that.
- Events more than five minutes in the past are not upcoming warnings.
- Explain the likely volatility/risk channel, not a guaranteed price direction.
- If an event is imminent, reduce confidence or recommend waiting for the release and post-release price confirmation; do not automatically suppress all possible setups without considering safe conditional levels.

## 7. Required report order

1. Run timestamp (Singapore time), session state, quote freshness, and data-quality warnings.
2. Current SPY price with source and timestamp; if stale, show last completed close separately and label it stale/reference only.
3. Market structure: 15m/1h first, daily context second; QQQ/VIX/US10Y/DXY background.
4. Bull / bear / neutral evidence weights.
5. Four setup families, with entry / trigger / stop / TP1 / TP2 / worst-fill R / eligibility / invalidation / permissions.
6. News from the latest 72 hours: source, publication/update time in SGT, title, link, verification status, SPY impact direction/channel, importance.
7. Upcoming macro/company catalysts in next three days, especially next 24h.
8. 1–3 session scenarios and explicit final decision: executable manual setup, conditional observation, or no trade.
9. Short risk note and data/source limitations.

## 8. Workflow, artifacts and persistence

- GitHub Actions workflow: `.github/workflows/task-b-spy.yml`.
- Allowed triggers: explicit `workflow_dispatch` or push to `manual-trigger.txt` only.
- Do not add schedule triggers.
- Keep test, analysis and artifact upload in the same manual workflow.
- Required artifacts: market data, data quality, trade analysis, market context, macro events, news JSON, backtest, validation, and Markdown report.
- Keep this file (`TASK_B_SPEC.md`) as the canonical durable specification. Update README to point here when rules change.
- The ChatGPT trigger phrase remains **“执行一次任务B”**. On that phrase, retrieve this spec/repository state before execution if the current conversation does not already contain the latest confirmed version.
- After code changes, inspect the diff/current file, run unit tests and the manual workflow, inspect job logs and generated report/artifacts, and verify Task A is unchanged.
- Never claim a change or workflow succeeded until GitHub confirms it.

## 9. Known issues / next engineering priorities (as of 2026-12-08)

1. **Massive integration:** adapter is implemented and tested. The 2026-12-08 manual run confirmed delayed SPY aggregates and HTTP 403 from the last-trade endpoint; the quote fell back to Yahoo and failed the 300-second freshness gate. A later diagnostic run returned HTTP 429, consistent with the free Stocks Basic limit of 5 requests/minute but not sufficient alone to identify the subscription. The Massive adapter now follows documented `next_url` pagination, rejects stale intraday bars so Yahoo fallback can run, and limits hourly history to 90 calendar days to stay within the 50,000 base-aggregate cap while retaining enough bars for short-term indicators. Verify the active subscription and exchange agreements in the Massive dashboard before treating data as real-time.
2. **Artifact packaging:** resolved; the current workflow upload list includes `output/spy-news.json`.
3. **News-source resilience:** current collector relies on Google News RSS. Build independent source adapters and source health metrics; use manual search as fallback during a live run.
4. **News quality:** add constituent/sector catalysts, verification status, source reputation, update-time handling, and explicit bullish/bearish/mixed/unclear impact reasoning.
5. **Stale-price presentation:** when quote/15m/1h data fail freshness checks, keep any daily-derived levels explicitly marked reference-only and non-executable. Do not make them look like current actionable limit orders.
6. **Macro calendar completeness:** preserve official-source provenance and partial/unavailable states; do not claim complete coverage when any official adapter fails.
7. **Report consistency:** make sure all displayed strategy weights, setup eligibility and final execution state agree; no stale data can produce an executable state.
8. **Regression coverage:** tests for stale quote, stale intraday frames, holidays/early closes/DST, no eligible TP1 >=1R setup, RSS partial failures, deduplication, timezone conversion, and artifact inclusion.

## 10. Separation from Task A

Task A repository: https://github.com/cfcf123/crypto-market-data

Task A is a separate cryptocurrency workflow. Its code, triggers, outputs, weights, email preferences and saved rules must not be modified as part of Task B. The last independently checked Task A commit on 2026-12-08 was `d7aa3905a2820e193de52d04dc5da80b1eca1c79`; re-check before making any future claim that it remains unchanged.
