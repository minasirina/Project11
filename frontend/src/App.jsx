import { useMemo, useState } from "react";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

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

function formatPercent(value) {
  if (value === null || value === undefined) return "N/A";
  return `${(Number(value) * 100).toFixed(1)}%`;
}

function formatAmount(value) {
  return `${Math.round(Number(value || 0)).toLocaleString()} AMD`;
}

function demoResult() {
  return {
    case_id: "RID-DEMO-0001",
    final_status: "APPROVED_BLACK_INCOME_DETECTED",
    original_dti: 0.72,
    adjusted_dti: 0.4615,
    documented_monthly_income: 250000,
    estimated_total_monthly_income: 140000,
    total_monthly_debt: 180000,
    decision_explanation: "Stable undocumented rental income was detected and DTI was recalculated.",
    ownership_data: {
      owner_full_name: "Aram Petrosyan",
      property_type: "apartment",
      property_address: "Yerevan, Komitas Ave. 22",
      ownership_confirmed: true
    },
    identity_match: {
      borrower_name: "Aram Petrosyan",
      extracted_owner_name: "Aram Petrosyan",
      jaccard_similarity: 1,
      threshold: 0.5,
      matched: true
    },
    rental_streams: [
      {
        sender_name: "Narek Sargsyan",
        monthly_amount: 140000,
        months_observed: 8,
        first_month: "2025-01",
        last_month: "2025-08",
        average_payment_day: 5,
        date_deviation_days: 1.2,
        amount_variation_ratio: 0.02,
        confidence: 1,
        confidence_label: "High",
        keyword_hits: ["rent", "բնակարան"]
      }
    ],
    fraud_analysis: {
      risk_score: 0.1,
      review_required: false,
      indicators: [
        {
          code: "ROUND_AMOUNTS",
          severity: "low",
          description: "Some rental payments are rounded amounts."
        }
      ]
    },
    ai_behavioral_score: {
      overall_score: 0.79,
      risk_segment: "low",
      fraud_penalty: 0.03,
      features: [
        { name: "Income stability", score: 0.93, reasoning: "Monthly rental amounts vary by less than 10%." },
        { name: "Rental predictability", score: 0.78, reasoning: "Payments arrive near the same day over 8 months." },
        { name: "Transaction consistency", score: 0.9, reasoning: "Bank transfers and rental keywords support the stream." },
        { name: "Payment discipline", score: 0.73, reasoning: "Regularity and tenure indicate disciplined payment behavior." }
      ]
    },
    processing_steps: loadingMessages.map((message, index) => ({
      phase: `phase_${index + 1}`,
      status: "completed",
      message
    }))
  };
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
  const [error, setError] = useState("");

  const dti = useMemo(() => (Number(income) > 0 ? Number(debt) / Number(income) : 1), [income, debt]);
  const ridActive = dti > 0.6;
  const dtiColor = dti < 0.4 ? "var(--green)" : dti <= 0.6 ? "var(--amber)" : "var(--red)";

  async function runAnalysis() {
    setError("");
    if (ridActive && (!ownershipFile || !statementFile)) {
      setError("DTI is above 60%, so both PDF documents are required.");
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

      const response = await fetch(`${API_BASE_URL}/api/v1/analyze`, { method: "POST", body: form });
      if (!response.ok) throw new Error(await response.text());
      setResult(await response.json());
    } catch (caught) {
      setError(`Analysis failed. Check that the backend is running on ${API_BASE_URL}. ${caught.message}`);
    } finally {
      window.clearInterval(timer);
      setLoading(false);
    }
  }

  function reset() {
    setResult(null);
    setError("");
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
    return <Results result={result} onReset={reset} />;
  }

  return (
    <main className="shell">
      <header>
        <div>
          <h1>RID System</h1>
          <p>AI-powered undocumented rental income detection and credit analysis.</p>
        </div>
        <span className="badge">Backend: {API_BASE_URL}</span>
      </header>

      <section className="grid">
        <div className="panel">
          <h2>Borrower input</h2>
          <label>Borrower full name</label>
          <input value={borrowerName} onChange={(event) => setBorrowerName(event.target.value)} />

          <label>Documented monthly income (AMD)</label>
          <input type="number" value={income} onChange={(event) => setIncome(event.target.value)} />

          <label>Total monthly debt (AMD)</label>
          <input type="number" value={debt} onChange={(event) => setDebt(event.target.value)} />

          <div className="dti-row">
            <span>Current DTI</span>
            <strong>{formatPercent(dti)}</strong>
          </div>
          <div className="progress">
            <div className="bar" style={{ width: `${Math.min(dti * 100, 100)}%`, background: dtiColor }} />
          </div>
          <p>{ridActive ? "RID is activated. Upload both PDFs to continue." : "Standard credit processing applies. Uploads are not required."}</p>

          {error && <div className="error">{error}</div>}

          <button onClick={runAnalysis}>Run backend analysis</button>
          <button className="secondary" onClick={() => setResult(demoResult())}>Load demo data</button>
        </div>

        <div className="panel">
          <h2>Document upload</h2>
          <p>PDF uploads appear only when DTI is above 60%.</p>
          {ridActive ? (
            <>
              <div className="upload">
                <label>Property ownership certificate (PDF)</label>
                <input type="file" accept="application/pdf,.pdf" onChange={(event) => setOwnershipFile(event.target.files?.[0] || null)} />
              </div>
              <div className="upload">
                <label>Bank statement (PDF)</label>
                <input type="file" accept="application/pdf,.pdf" onChange={(event) => setStatementFile(event.target.files?.[0] || null)} />
              </div>
            </>
          ) : (
            <div className="card">No upload is required while documented DTI is at or below 60%.</div>
          )}
        </div>
      </section>
    </main>
  );
}

function Results({ result, onReset }) {
  const fraud = result.fraud_analysis || { risk_score: 0, indicators: [] };
  const score = result.ai_behavioral_score || { overall_score: 0, features: [] };
  const streams = result.rental_streams || [];

  return (
    <main className="shell">
      <div className={`status-banner ${statusClass(result.final_status)}`}>
        <h1>{result.final_status}</h1>
        <p>{result.decision_explanation}</p>
      </div>

      <div className="metrics">
        <Metric label="DTI before" value={formatPercent(result.original_dti)} />
        <Metric label="DTI after" value={formatPercent(result.adjusted_dti)} />
        <Metric label="Rental income" value={formatAmount(result.estimated_total_monthly_income)} />
        <Metric label="AI score" value={formatPercent(score.overall_score)} />
      </div>

      <section className="grid">
        <div className="panel">
          <h2>Property verification</h2>
          <p>Owner: {result.ownership_data?.owner_full_name || "N/A"}</p>
          <p>Property type: {result.ownership_data?.property_type || "N/A"}</p>
          <p>Address: {result.ownership_data?.property_address || "N/A"}</p>
          <p>Ownership confirmed: {result.ownership_data?.ownership_confirmed ? "yes" : "no"}</p>
          <p>Identity match: {result.identity_match ? formatPercent(result.identity_match.jaccard_similarity) : "N/A"}</p>
        </div>

        <div className="panel">
          <h2>Risk summary</h2>
          <p>Fraud risk score: {fraud.risk_score}</p>
          <p>Manual review: {result.manual_review?.required ? `yes (${result.manual_review.queue_id})` : "no"}</p>
          <p>Risk segment: {score.risk_segment || "N/A"}</p>
          <p>Case ID: {result.case_id}</p>
        </div>
      </section>

      <section className="panel">
        <h2>AI behavioral score</h2>
        {(score.features || []).map((feature) => (
          <div className="card" key={feature.name}>
            <strong>{feature.name}: {formatPercent(feature.score)}</strong>
            <div className="scorebar"><span style={{ width: `${Math.round(feature.score * 100)}%` }} /></div>
            <p>{feature.reasoning}</p>
          </div>
        ))}
      </section>

      <section className="grid">
        <div className="panel">
          <h2>Rental streams</h2>
          {streams.map((stream) => (
            <div className="card" key={`${stream.sender_name}-${stream.first_month}`}>
              <strong>{stream.sender_name}</strong>
              <p>{formatAmount(stream.monthly_amount)} / month</p>
              <p>{stream.months_observed} months · {stream.confidence_label} confidence · date deviation {stream.date_deviation_days} days</p>
              <p>Keywords: {(stream.keyword_hits || []).join(", ") || "none"}</p>
            </div>
          ))}
          {!streams.length && <p>No qualifying rental stream detected.</p>}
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

      <section className="panel">
        <h2>Processing trace</h2>
        <div className="trace">
          {(result.processing_steps || []).map((step, index) => (
            <p key={`${step.phase}-${index}`}>{index + 1}. [{step.phase}/{step.status}] {step.message}</p>
          ))}
        </div>
        <button onClick={onReset}>New analysis</button>
      </section>
    </main>
  );
}

function Metric({ label, value }) {
  return (
    <div className="metric">
      {label}
      <strong>{value}</strong>
    </div>
  );
}
