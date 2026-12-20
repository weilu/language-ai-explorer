import { useParams } from "react-router";

import type { Bundle } from "../data/types";
import { NotFound } from "./NotFound";

export function LanguageProfile({ bundle }: { bundle: Bundle }) {
  const { key } = useParams();
  const language = bundle.languages.find((l) => l.key === key);
  if (!language) return <NotFound what="Language" />;
  return (
    <section className="page-intro">
      <h1 tabIndex={-1}>{language.name}</h1>
    </section>
  );
}
