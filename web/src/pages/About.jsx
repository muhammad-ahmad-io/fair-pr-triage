import { Card } from '../components/ui'
import { PageTitle } from '../components/anim'

const STEPS = [
  ['1. Data', 'AIDev v5 (MSR 2026) plus the GitHub GraphQL API: 11,628 pull requests from outside contributors in 49 repositories, December 2024 to October 2026. Target: not merged within 30 days of opening.'],
  ['2. Features', '48 signals known when a PR is opened: size, description, AI-agent signature, repository context, and 15 track-record features of the project and the author, each computed only from earlier events. Two leaks were found and removed.'],
  ['3. Models', 'Logistic regression (also with text), Naive Bayes, a decision tree, a random forest, XGBoost, a linear SVM, an MLP and an ensemble, against a Dummy baseline and copies of two real "anti-slop" filters. Time-based 70/30 split; tuning with repository-grouped cross-validation.'],
  ['4. Results', 'Best PR-AUC 0.792 (random: 0.33) and about 82% accuracy. The rule-based filters are no better than chance.'],
  ['5. Fairness', 'Accurate models push back good first-time contributions several times more often than others. A separate, stricter threshold for first-time human contributors, chosen on training data, brings their false-positive rate in line with everyone else\'s.'],
  ['6. The AI layer', 'Optional. Coach AI, a language model, rewrites the ML model\'s own output into plain language and answers questions from the project documentation. It never sees the PR\'s title or text, never changes a score, and any number it writes that the model did not produce is rejected.'],
]

export default function About() {
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <PageTitle title="How it" accent="works" />
      <p className="text-ink2">Fair PR Triage ranks a review queue; it never closes a pull request, and by default never posts on one.</p>
      {STEPS.map(([t, body]) => <Card key={t} title={t}><p className="text-sm leading-relaxed text-ink2">{body}</p></Card>)}
      <Card title="Limits we know about">
        <ul className="list-disc space-y-1 pl-5 text-sm text-ink2">
          <li>50 repositories with more than 100 stars; small projects are untested.</li>
          <li>"Not merged" includes stale or replaced PRs, so the label is noisy.</li>
          <li>Live history looks back 180 days; training used the full history since December 2024.</li>
          <li>The model learned associations, not causes. A score is a hint for ordering, never a verdict on a person.</li>
        </ul>
      </Card>
    </div>
  )
}
