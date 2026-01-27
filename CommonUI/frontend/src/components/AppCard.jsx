export default function AppCard({ app }) {
  return (
    <div className="card">
      <h3>{app.name}</h3>
      <p>{app.description}</p>

      <a href={app.url} target="_blank" rel="noreferrer" className="explore">
        Explore <span>→</span>
      </a>
    </div>
  );
}
