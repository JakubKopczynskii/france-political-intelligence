import type { Metadata } from 'next'
import Link from 'next/link'
import { readData } from '@/lib/meridian/data'
import type { ForecastIndex, HistoryIndex, Intelligence, Markets, ThemeCard, ThemeDetail } from '@/lib/meridian/types'
import { PageHeader, Prose, Section } from '@/components/meridian/ui'

export const metadata: Metadata = { title: 'Methodology' }

const PRINCIPLES = [
  ['Facts, claims and interpretation are kept apart', 'Official releases are labelled as such; publisher reports are claims; analysis is marked as analysis. Scenario steps are tagged observed, historical or assumption.'],
  ['No number without a method', 'Every probability states how it was produced and is shown next to a simple baseline. Where no defensible number exists, the forecast is qualitative (Tier D) and is not scored.'],
  ['Probability is not confidence', 'A 50% forecast from a good model and a 50% guess are different things. Each forecast carries a separate method-confidence label, and models that fail their backtest are marked experimental.'],
  ['The record cannot be rewritten', 'Forecasts live in an append-only, hash-chained file in the public repository. Updates add snapshots; nothing is deleted. Automated checks fail if any past line changes.'],
  ['History informs, it does not repeat', 'Historical parallels are matched on shared economic mechanisms and structural attributes, and every match lists the differences that limit it.'],
  ['Small samples are flagged', 'Sample sizes are shown everywhere. Scores are not interpreted before 30 forecasts have resolved.'],
]

export default function MethodologyPage() {
  const intel = readData<Intelligence>('intelligence.json')
  const hist = readData<HistoryIndex>('history/index.json')
  const fc = readData<ForecastIndex>('forecasts/index.json')
  const markets = readData<Markets>('markets.json')
  const firstTheme = readData<{ themes: ThemeCard[] }>('themes/index.json')?.themes[0]
  const theme = firstTheme ? readData<ThemeDetail>(`themes/${firstTheme.slug}.json`) : null
  return (
    <div className="mx-auto max-w-[1080px] px-4 pt-6 md:px-6 md:pt-10">
      <PageHeader kicker="Methodology" title="How Meridian works, and where it can be wrong" />
      <Section title="Principles">
        <div className="grid gap-3 md:grid-cols-2">
          {PRINCIPLES.map(([h, b]) => <div key={h} className="rounded-md border border-sys-border p-4"><h3 className="text-[14px] font-medium">{h}</h3><p className="mt-1 text-[13px] leading-relaxed text-sys-muted">{b}</p></div>)}
        </div>
      </Section>
      <Section title="Today's Intelligence">
        <Prose>{intel && Object.values(intel.method).map(v => <p key={v}>{v}</p>)}</Prose>
      </Section>
      <Section title="Historical Echoes"><Prose><p>{hist?.matching_method}</p></Prose></Section>
      <Section title="Market Impact">
        <Prose>
          <p>{theme?.event_study_result?.method}</p>
          <p>{theme?.factor_model_result?.method}</p>
          <p>Cross-check: the downside-scenario factor estimate is compared with the median 20-day move after past episodes (which are mostly stress events). The methods “agree” when both point the same way, “disagree” when they point in opposite directions, and are “inconclusive” when either is close to zero. Agreement is weak evidence with so few episodes; disagreement is a warning that at least one method does not fit the current situation.</p>
          <p>{markets?.notes.derived_only} {markets?.notes.units}</p>
        </Prose>
      </Section>
      <Section title="Forecasts">
        <Prose>
          {fc && Object.entries(fc.tiers).map(([k, v]) => <p key={k}><strong className="text-sys-text">Tier {k}.</strong> {v}</p>)}
          <p>{fc?.update_rule}</p>
          <p>Scoring uses the Brier score (mean squared difference between probability and outcome) and log loss, on the last snapshot recorded before each forecast closed. Calibration groups forecasts into 10-point bands and compares the average forecast with how often the events happened.</p>
        </Prose>
      </Section>
      <Section title="Known limitations">
        <Prose>
          <ul className="list-disc pl-5">
            <li>Historical case write-ups are AI-assisted drafts whose citations have not yet been independently checked.</li>
            <li>News coverage is limited to official central-bank and government feeds; commercial news is not collected.</li>
            <li>The US recession model does not beat its base-rate baseline in backtests and is labelled experimental.</li>
            <li>Market estimates use linear sensitivities from the last ten years; crises are non-linear.</li>
            <li>Some source terms are still marked “to verify”; see <Link href="/sources" className="underline">Data sources</Link>.</li>
            <li>The site is rebuilt on a schedule; between builds the data can be up to a day old. A banner appears if it is older than expected.</li>
          </ul>
        </Prose>
      </Section>
      <Section title="France 2027 module">
        <Prose><p>The original France political-risk module (polling model, scenarios, CAC 40 exposures and demo portfolio) keeps its own methods page: <Link href="/france/methodology" className="underline">France methodology</Link>.</p></Prose>
      </Section>
    </div>
  )
}
