import AppCard from "../components/AppCard";

const apps = [
  {
    name: "Debugger",
    description: "AI-powered debugging assistant to help you understand and fix errors.",
    url: "http://localhost:5176"
  },
  {
    name: "Leetcode",
    description: "Practice algorithmic problems with guided AI explanations.",
    url: "http://localhost:5175"
  },
  {
    name: "Pair Programmer",
    description: "Collaborate with an AI partner that thinks like a senior engineer.",
    url: "http://localhost:3000"
  },
  {
    name: "Project Builder",
    description: "Build real-world projects step by step with AI guidance.",
    url: "http://localhost:5177"
  }
];

export default function Dashboard() {
  return (
    <div className="page">
      <section className="hero">
        <h1>CodeMentorAI</h1>
        <p className="subtitle">
          CodeMentorAI is an innovative educational platform that leverages AI
          to transform the way developers learn to code, debug, and solve problems.
        </p>
        <p className="subtitle">
          Our platform consists of four powerful tools designed to support every
          stage of the coding journey — from project creation to algorithmic
          problem-solving.
        </p>
      </section>

      <section className="cards">
        {apps.map(app => (
          <AppCard key={app.name} app={app} />
        ))}
      </section>

      <footer className="footer">
        <p>
          © CodeMentorAI
        </p>
        <p className="footer-quote">
          JSSSTU Final Year Project
        </p>
      </footer>
    </div>
  );
}
