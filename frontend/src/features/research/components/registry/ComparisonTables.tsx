import { SectionHeading } from "@/features/research/components/experiment/ui";
import { formatComparison } from "@/features/research/model/optimization";
import type { Comparison } from "@/features/research/model/registry";

/**
 * The metric categories of a comparison and what it cannot show (labs M7).
 * Shared by the run comparison and the model version comparison (M8): each
 * column is one compared item, named by `column`, so the same run may fill
 * two columns.
 */
export function ComparisonTables({
  comparison,
  column,
}: {
  comparison: Comparison;
  column: (index: number) => { name: string; detail: string };
}) {
  const { items, scopes } = comparison;
  return (
    <>
      {comparison.categories.map((category) => (
        <section
          key={category.id}
          className="xd-section"
          aria-labelledby={`${category.id}-title`}
        >
          <SectionHeading
            id={category.id}
            eyebrow={category.label.toUpperCase()}
            title={category.label}
          />
          <div className="table-scroll xd-table xd-table-full">
            <table>
              <caption className="sr-only">{category.label}</caption>
              <thead>
                <tr>
                  <th scope="col">Metric</th>
                  {items.map((_, index) => {
                    const { name, detail } = column(index);
                    return category.scoped ? (
                      scopes.map((scope) => (
                        <th
                          scope="col"
                          key={`${index}-${scope.id}`}
                          className={`num${scope.sample === "in" ? " is-sample-in" : ""}`}
                        >
                          {name}
                          <small>{scope.label}</small>
                        </th>
                      ))
                    ) : (
                      <th scope="col" key={index} className="num">
                        {name}
                        <small>{detail}</small>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody>
                {category.metrics.map((metric) => (
                  <tr key={metric.id}>
                    <th scope="row">{metric.label}</th>
                    {metric.values.map((values, index) =>
                      category.scoped ? (
                        scopes.map((scope) => (
                          <td
                            key={`${index}-${scope.id}`}
                            className={`num${scope.sample === "in" ? " is-sample-in" : ""}`}
                          >
                            {formatComparison(values[scope.id], metric.unit)}
                          </td>
                        ))
                      ) : (
                        <td key={index} className="num">
                          {formatComparison(values.run, metric.unit)}
                        </td>
                      ),
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {category.scoped ? (
            <p className="xd-hint">
              Shaded columns are in sample: the data the configuration was
              chosen on. A study has no full-history or walk-forward figures.
            </p>
          ) : null}
        </section>
      ))}

      {comparison.unavailable.length ? (
        <section className="xd-section" aria-labelledby="unavailable-title">
          <SectionHeading
            id="unavailable"
            eyebrow="NOT MEASURED YET"
            title="What this comparison cannot show"
          />
          <ul className="xd-hint">
            {comparison.unavailable.map((gap) => (
              <li key={gap.category}>
                <strong>{gap.metrics.join(", ")}</strong>: {gap.reason}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </>
  );
}
