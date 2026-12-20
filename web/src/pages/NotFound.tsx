import { Link } from "react-router";

export function NotFound({ what = "Page" }: { what?: string }) {
  return (
    <section className="page-intro">
      <h1 tabIndex={-1}>{what} not found</h1>
      <p>The link may be out of date, or the identifier isn’t in this data release.</p>
      <p><Link to="/">Go to the overview</Link></p>
    </section>
  );
}
