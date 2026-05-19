import { useMemo, useState } from "react";

const loadingMessages = [
  "Calculating documented DTI...",
  "Verifying PDF document requirements...",
  "Extracting ownership certificate text...",
  "Matching borrower and property owner...",
  "Parsing bank statement transactions...",
  "Detecting recurring rental streams...",
  "Running fraud indicators...",
  "Building explainable behavioral score..."
];

function statusClass(status) {
  if (status === "APPROVED_BLACK_INCOME_DETECTED" || status === "STANDARD_CREDIT_PROCESSING") return "green";
  if (status === "REVIEW_REQUIRED") return "amber";
  return "red";
}

export default function App() {
  const [borrowerName, setBorrowerName] = useState("Aram Petrosyan");
  const [income, setIncome] = useState(250000);
  const [debt, setDebt] = useState(180000);
  const [ownershipFile, setOwnershipFile] = useState(null);
  const [statementFile, setStatementFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [loadingIndex, setLoadingIndex] = useState(0);

  const dti = useMemo(() => (Number(income) > 0 ? Number(debt) / Number(income) : 1), [income, debt]);
  const ridActive = dti > 0.6;
  const dtiColor = dti < 0.4 ? "var(--green)" : dti <= 0.6 ? "var(--amber)" : "var(--red)";

  async function runAnalysis() {
    if (ridActive && (!ownershipFile || !statementFile)) {
      window.alert("Please upload both required PDF files.");
      return;
    }
    setResult(null);
    setLoading(true);
    setLoadingIndex(0);
    const timer = window.setInterval(() => setLoadingIndex((idx) => (idx + 1) % loadingMessages.length), 950);
    try {
      const form = new FormData();
      form.append("borrower_name", borrowerName);
      form.append("documented_monthly_income", income);
      form.append("total_monthly_debt", debt);
      if (ownershipFile) form.append("ownership_certificate", ownershipFile);
      if (statementFile) form.append("bank_statement", statementFile);
      const response = await fetch("http://localhost:8000/api/v1/analyze", { method: "POST", body: form });
      if (!response.ok) throw new Error(await response.text());
      setResult(await response.json());
    } finally {
      window.clearInterval(timer);
      setLoading(false);
    }
  }

  function loadDemo() {
    setResult({
      case_id: "RID-DEMO-0001",
      final_status: "APPROVED_BLACK_INCOME_DETECTED",
      original_dti: 0.72,
      adjusted_dti: 0.4615,
      estimated_total_monthly_income: 140000,
      decision_explanation: "Stable undocumented rental income was detected and DTI was recalculated.",
      ownership_data: { owner_full_name: "Aram Petrosyan", property_address: "Yerevan, Komitas Ave. 22" },
      identity_match: { jaccard_similarity: 1 },
      rental_streams: [{ sender_name: "Narek Sargsyan", monthly_amount: 140000, months_observed: 8, confidence_label: "High", keyword_hits: ["rent", "բնակարան"] }],
      fraud_analysis: { risk_score: 0.1, indicators: [{ code: "ROUND_AMOUNTS", severity: "low", description: "Some payments are rounded amounts." }] },
      ai_behavioral_score: {
        overall_score: 0.79,
        risk_segment: "low",
        features: [
          { name: "Income stability", score: 0.93, reasoning: "Monthly rental amounts vary by less than 10%." },
          { name: "Rental predictability", score: 0.78, reasoning: "Payments arrive near the same day over 8 months." },
          { name: "Transaction consistency", score: 0.9, reasoning: "Bank transfers and rental keywords support the stream." },
          { name: "Payment discipline", score: 0.73, reasoning: "Regularity and tenure indicate disciplined payment behavior." }
        ]
      },
      processing_steps: loadingMessages.map((message, index) => ({ phase: `phase_${index + 1}`, status: "completed", message }))
    });
  }

  if (loading) {
    return (
      <main className="shell">
        <section className="panel loading">
          <div className="spinner" />
          <p>{loadingMessages[loadingIndex]}</p>
        </section>
      </main>
    );
  }

  if (result) {
    const fraud = result.fraud_analysis || { risk_score: 0, indicators: [] };
    const score = result.ai_behavioral_score || { overall_score: 0, features: [] };
    return (
      <main className="shell">
        <div className={`status-banner ${statusClass(result.final_status)}`}>
          <h1>{result.final_status}</h1>
          <p>{result.decision_explanation}</p>
        </div>
        <div className="metrics">
          <div className="metric">DTI before<strong>{(result.original_dti * 100).toFixed(1)}%</strong></div>
          <div className="metric">DTI after<strong>{result.adjusted_dti == null ? "N/A" : `${(result.adjusted_dti * 100).toFixed(1)}%`}</strong></div>
          <div className="metric">Rental income<strong>{Math.round(result.estimated_total_monthly_income || 0).toLocaleString()} AMD</strong></div>
          <div className="metric">AI score<strong>{Math.round((score.overall_score || 0) * 100)}%</strong></div>
        </div>
        <section className="grid">
          <div className="panel">
            <h2>AI behavioral score</h2>
            {(score.features || []).map((feature) => (
              <div className="card" key={feature.name}>
                <strong>{feature.name}: {Math.round(feature.score * 100)}%</strong>
                <div className="scorebar"><span style={{ width: `${Math.round(feature.score * 100)}%` }} /></div>
                <p>{feature.reasoning}</p>
              </div>
            ))}
          </div>
          <div className="panel">
            <h2>Fraud indicators</h2>
            {(fraud.indicators || []).map((indicator) => (
              <div className="card" key={indicator.code}>
                <strong>{indicator.code}</strong>
                <p>{indicator.severity} · {indicator.description}</p>
              </div>
            ))}
            {!fraud.indicators?.length && <p>No fraud indicators detected.</p>}
          </div>
        </section>
        <button onClick={() => setResult(null)}>New analysis</button>
      </main>
    );
  }

  return (
    <main className="shell">
      <header>
        <div>
          <h1>RID System</h1>
          <p>AI-powered undocumented rental income detection and credit analysis.</p>
        </div>
        <span className="badge">DTI activation gate: &gt; 60%</span>
      </header>
      <section className="grid">
        <div className="panel">
          <h2>Borrower Input</h2>
          <label>Borrower full name</label>
          <input value={borrowerName} onChange={(event) => setBorrowerName(event.target.value)} />
          <label>Documented monthly income (AMD)</label>
          <input type="number" value={income} onChange={(event) => setIncome(event.target.value)} />
          <label>Total monthly debt (AMD)</label>
          <input type="number" value={debt} onChange={(event) => setDebt(event.target.value)} />
          <div className="dti-row"><span>Current DTI</span><strong>{(dti * 100).toFixed(1)}%</strong></div>
          <div className="progress"><div className="bar" style={{ width: `${Math.min(dti * 100, 100)}%`, background: dtiColor }} /></div>
          <p>{ridActive ? "RID is activated. Upload both PDFs to continue." : "Standard credit processing applies. Uploads are not required."}</p>
          <button onClick={runAnalysis}>Run analysis</button>
          <button className="secondary" onClick={loadDemo}>Load demo data</button>
        </div>
        <div className="panel">
          <h2>Document Upload</h2>
          {ridActive ? (
            <>
              <label>Property ownership certificate (PDF)</label>
              <input type="file" accept="application/pdf,.pdf" onChange={(event) => setOwnershipFile(event.target.files?.[0])} />
              <label>Bank statement (PDF)</label>
              <input type="file" accept="application/pdf,.pdf" onChange={(event) => setStatementFile(event.target.files?.[0])} />
            </>
          ) : (
            <div className="card">No document upload required while DTI is at or below 60%.</div>
          )}
        </div>
      </section>
    </main>
  );
}
