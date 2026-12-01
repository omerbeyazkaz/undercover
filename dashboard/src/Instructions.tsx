import { type Text, useApi } from "./api";

export function Instructions() {
  const { data, error } = useApi<Text>("/instructions");
  if (error) return <p className="error">Couldn't load the instructions.</p>;
  if (!data) return <p>Loading the instructions.</p>;

  return (
    <>
      <h1>Agent instructions</h1>
      <p className="note">
        The UnderCover Agent works every claim from these instructions. They are
        read only.
      </p>
      <section className="panel">
        <pre className="instructions">{data.text}</pre>
      </section>
    </>
  );
}
