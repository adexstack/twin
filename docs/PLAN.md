# Improvement Plan — Career Digital Twin

> **Status: delivered.** This is the completed recruiter-conversion roadmap, retained as
> a record of what was specified and why. It is written as instructions to a coding
> agent, so read it in the past tense — the requirements below describe the app as it
> now behaves, not outstanding work. `docs/DECISIONS.md` records what was decided along
> the way.

Source: review the current project implementation and improve with the below plan. 

Implement all in iterative phases, one phase at a time. Each phase should be fully implemented and verified before moving to the next.

Ask for my inputs when ambiguities arise, and do not make assumptions. If a task requires a fact or number that is not present in the source material, mark it with `<!-- NEEDS EVIDENCE: ... -->` and report it back to me for clarification.

Status legend: `[ ]` not started · `[~]` in progress · `[x]` done and verified

---

# Recruiter Conversion and Smart CV Routing

## 1. Business Objective

Improve the Digital Twin’s value as a recruitment and employability tool by enabling recruiters to:

* Learn about Seyi’s experience through conversation.
* Access the CV most relevant to their vacancy.
* Review supporting evidence through LinkedIn and GitHub.
* Contact Seyi without unnecessary navigation.
* Understand why a particular CV has been recommended.

The application must not simply provide undifferentiated CV download links. It should intelligently recommend the most relevant CV while keeping every alternative available.

---

## 2. Primary Recruiter Actions

The application should support the following recruiter actions:

* Download CV
* Contact Seyi
* View LinkedIn
* View GitHub

### UI Placement

#### Header

Display:

* Download CV — primary call-to-action
* Contact Seyi — secondary call-to-action

The header should remain uncluttered. LinkedIn and GitHub should not be duplicated in the header unless represented by small, unobtrusive icons.

#### Main Experience

The Digital Twin conversation should remain the primary feature.

Where relevant, responses may include contextual actions such as:

* Download recommended CV
* View alternative CVs
* Contact Seyi
* View relevant project on GitHub

#### Footer

Display:

* LinkedIn
* GitHub

LinkedIn and GitHub should remain in the footer as supporting professional links. Download
CV and Contact Seyi are available from the header and are not duplicated in the footer.

---

## 3. Available CV Profiles

The system will provide three CV variants.

### AI Quality and LLM Evaluation CV
"cvs/Seyi_Adedokun_AI_LLM_RAG_MCP_QA_Lead_CV.pdf"
Recommended for roles involving:

* AI Quality Engineering
* LLM Evaluation
* RAG Evaluation
* Agentic AI Testing
* Generative AI Testing
* AI Test Automation
* LLM-as-a-Judge
* DeepEval or RAGAS
* Prompt, grounding and hallucination testing
* MCP and tool-calling workflow validation
* AI-focused SDET responsibilities

### Principal Quality Engineering CV
"cvs/Seyi_Adedokun_Senior_SDET_Principal_Test_Engineer_CV.pdf"
Recommended for roles involving:

* Principal Test Engineering
* Test Leadership
* Quality Engineering Leadership
* Test Architecture
* SDET
* Automation Framework Development
* API and UI Automation
* Playwright, Selenium, Pytest or CI/CD
* Enterprise Test Strategy
* Financial Crime Technology
* Financial Messaging and ISO 20022
* Performance and Reliability Testing
* QA or UAT Leadership

### Data Quality and Databricks Test Lead CV
"cvs/Seyi_Adedokun_Data_Quality_Databricks_Test_Lead_CV.pdf"
Recommended for roles involving:

* Data Quality Engineering
* Databricks workflow and job-output validation
* Delta Lake and Medallion architecture (bronze, silver, gold layers)
* ETL and ELT testing
* Data pipeline regression testing
* SQL checks, data rules and transformation logic
* Data reconciliation, lineage and control validation
* CI/CD data quality gates
* Large-scale cloud migration data validation

---

## 4. CV Selection Priority

The application should use the following decision order:

1. Respect the recruiter’s explicit CV selection.
2. Analyse a pasted job description, when provided.
3. Infer intent from the current conversation.
4. Ask the recruiter a routing question when intent remains unclear.
5. Recommend a default CV while retaining access to every alternative.

The system must never prevent the recruiter from accessing any CV.

---

## 5. Download CV Interaction

When the recruiter selects **Download CV**, open a modal, drawer or dedicated selection panel.

### Initial Prompt

**Which type of role are you considering Seyi for?**

Provide the following options:

1. AI Quality / LLM Evaluation / Agentic AI
2. Principal Test Engineer / Test Lead / QA Leadership
3. Data Quality / Databricks / ETL Testing
4. Not sure — recommend the best CV
5. Paste a job description

### Explicit Selection Behaviour

If the recruiter selects:

#### AI Quality / LLM Evaluation / Agentic AI

Display:

**Recommended CV**

AI Quality & LLM Evaluation CV

Supporting text:

Best suited to AI Quality Engineering, RAG evaluation, LLM testing, agentic workflow testing and AI-focused automation roles.

Actions:

* Download AI Quality & LLM Evaluation CV
* View Principal Quality Engineering CV
* View Data Quality & Databricks Test Lead CV

#### Principal Test Engineer / Test Lead / QA Leadership

Display:

**Recommended CV**

Principal Quality Engineering CV

Supporting text:

Best suited to Principal Test Engineer, Test Lead, Test Architect, SDET and Quality Engineering Leadership roles.

Actions:

* Download Principal Quality Engineering CV
* View AI Quality & LLM Evaluation CV
* View Data Quality & Databricks Test Lead CV

#### Data Quality / Databricks / ETL Testing

Display:

**Recommended CV**

Data Quality & Databricks Test Lead CV

Supporting text:

Best suited to Data Quality Engineering, Databricks and ETL validation, data pipeline testing, SQL and transformation-logic checks, and data reconciliation roles.

Actions:

* Download Data Quality & Databricks Test Lead CV
* View AI Quality & LLM Evaluation CV
* View Principal Quality Engineering CV

#### Not Sure

Use the current conversation to determine the most relevant CV.

If insufficient evidence exists, ask:

**What role or skills are most important for this opportunity?**

Allow the recruiter to provide a role title, short description or job description.

---

## 6. Conversational Intent Inference

The Digital Twin should infer recruiter intent from questions asked during the conversation.

### Example: AI-Focused Intent

Recruiter question:

“What experience does Seyi have testing RAG systems?”

Expected response:

“Seyi has practical experience evaluating RAG systems for retrieval quality, grounding, faithfulness, hallucination risk and response relevance. Based on your interest in AI quality and LLM evaluation, his AI-focused CV is likely to be the most relevant.”

Display:

**Recommended: AI Quality & LLM Evaluation CV**

Actions:

* Download recommended CV
* View Principal Quality Engineering CV

### Example: Principal Quality Engineering Intent

Recruiter question:

“What experience does Seyi have leading enterprise automation strategy?”

Expected response:

“Seyi has led quality engineering, test automation and UAT across complex financial-services and financial-crime platforms. Based on your interest in quality leadership and enterprise automation, his Principal Quality Engineering CV is likely to be the most relevant.”

Display:

**Recommended: Principal Quality Engineering CV**

Actions:

* Download recommended CV
* View AI Quality & LLM Evaluation CV

---

## 7. Intent Classification Rules

The classifier should return one of the following controlled values:

* `AI_LLM`
* `PRINCIPAL_QE`
* `DATA_QUALITY`
* `HYBRID`
* `UNKNOWN`

The language model must not generate file names, URLs or download paths directly. It should only return the classification, confidence score and a short explanation.

### AI/LLM Indicators

Examples include:

* AI quality
* LLM
* RAG
* Generative AI
* Agentic AI
* AI agent
* MCP
* Tool calling
* DeepEval
* RAGAS
* LangChain
* LangGraph
* Prompt evaluation
* Hallucination
* Grounding
* Faithfulness
* Retrieval evaluation
* LLM-as-a-Judge

### Principal Quality Engineering Indicators

Examples include:

* Principal Test Engineer
* Test Lead
* QA Lead
* Test Architect
* SDET
* Quality Engineering
* Automation framework
* Playwright
* Selenium
* Pytest
* API testing
* CI/CD
* Test strategy
* UAT leadership
* Financial crime platforms
* ISO 20022
* Performance testing

### Data Quality Indicators

Examples include:

* Data quality
* Databricks
* Delta Lake
* Medallion architecture
* Bronze, silver or gold layers
* ETL or ELT
* Data pipeline
* Data validation
* Data reconciliation
* Data lineage
* SQL checks
* Data testing

Some indicators are broader than others. "Quality" and "automation" appear in almost every
quality-engineering vacancy, and "quality" also appears inside "data quality" — so a
classifier that counts raw matches will misroute a data-quality role to the Principal
Quality Engineering CV. Broad indicators must therefore carry less weight than
profile-specific ones.

### Hybrid Intent

Classify the opportunity as `HYBRID` when the role strongly combines two or more of the
profiles, such as:

* AI Test Lead
* Principal AI Quality Engineer
* AI Test Architect
* Quality Engineering Lead for an AI platform
* Senior SDET working on LLM or agentic systems
* Data Quality Lead for an AI or analytics platform
* Databricks Test Lead with test-architecture ownership

For hybrid roles:

* Recommend the CV with the strongest match.
* Explain that the role spans more than one profile.
* Keep every alternative CV equally accessible.
* Consider recommending that the recruiter review the alternatives.

---

## 8. Recommendation Confidence

Suggested confidence behaviour:

* High confidence: automatically recommend one CV.
* Medium confidence: recommend one CV but clearly expose the alternatives.
* Low confidence: ask the recruiter to select a role category or paste the job description.

The confidence score should be used internally and should not normally be displayed to recruiters.

Example internal response:

```json
{
  "classification": "AI_LLM",
  "confidence": 0.89,
  "reason": "The recruiter asked about RAG evaluation, hallucination testing and agentic workflows."
}
```

---

## 9. Job Description Matching

Provide an optional feature:

**Hiring for a specific role? Paste the job description and I’ll recommend the most relevant CV.**

The application should analyse the job description against every CV profile and return:

* Recommended CV
* Short explanation
* Most relevant strengths
* Alternative CVs
* Download actions

Example:

**Recommended: AI Quality & LLM Evaluation CV**

“This role emphasises RAG evaluation, Python test automation, agentic workflows and LLM observability, which align most closely with Seyi’s AI-focused CV.”

Relevant strengths:

* RAG and LLM evaluation
* Python and Pytest
* Agentic workflow testing
* DeepEval and LLM-as-a-Judge
* API and automation engineering

Actions:

* Download AI Quality & LLM Evaluation CV
* View Principal Quality Engineering CV
* Contact Seyi

The application must not claim that Seyi possesses a skill unless it is supported by the approved profile content.

---

## 10. Download Security and File Handling

Use fixed, server-controlled identifiers for CV downloads.

Example:

```text
AI_LLM_CV
PRINCIPAL_QE_CV
DATA_QUALITY_CV
```

The backend should map these identifiers to approved PDF files.

The language model must never be allowed to:

* Construct a file-system path.
* Select an arbitrary file.
* Generate a download URL.
* Access unpublished CV versions.
* Modify CV content dynamically.

Recommended file naming:

```text
Seyi-Adedokun-AI-Quality-LLM-Evaluation-CV.pdf
Seyi-Adedokun-Principal-Quality-Engineering-CV.pdf
Seyi-Adedokun-Data-Quality-Databricks-Test-Lead-CV.pdf
```

CV files should be:

* Version controlled.
* Stored outside the prompt or knowledge-base content.
* Served through approved application routes.
* Replaceable without changing conversational logic.
* Tested to confirm that the correct file is returned.

---

## 11. Contact Seyi

The **Contact Seyi** action should be more prominent than LinkedIn and GitHub.

It may open a contact panel containing:

* Email action
* LinkedIn contact option
* Short enquiry form
* Role title
* Company
* Optional job description
* Recruiter message

Avoid exposing unnecessary personal information.

Suggested call-to-action:

**Interested in discussing an opportunity? Contact Seyi**

---

## 12. Analytics

Capture anonymous recruiter interaction events where legally and technically appropriate.

Suggested events:

* `download_cv_opened`
* `cv_category_selected`
* `job_description_submitted`
* `cv_recommended`
* `recommended_cv_downloaded`
* `alternative_cv_downloaded`
* `linkedin_clicked`
* `github_clicked`
* `contact_seyi_clicked`

Suggested metadata:

* Recommended CV type
* Recommendation source: explicit selection, conversation or job description
* Whether the recommended or an alternative CV was downloaded
* Role category
* Session identifier

Do not store the full pasted job description unless this is clearly disclosed and required.

---

## 13. README Requirements

The repository README should include:

### Business Objective

Explain the recruitment problem the Digital Twin solves and how it improves candidate discovery.

### Key Features

Include:

* Conversational career exploration
* Grounded responses based on approved career information
* Smart CV recommendation
* Job-description matching
* Recruiter contact actions
* GitHub and LinkedIn integration

### Architecture Diagram

Show:

* Frontend
* Backend API
* LLM provider
* Career knowledge source
* Retrieval or context layer
* Intent classifier
* CV routing service
* Approved CV storage
* Deployment platform
* Analytics or observability layer

### Technology Stack

Document:

* Frontend framework
* Backend framework
* LLM integration
* Retrieval or context implementation
* Hosting platform
* Testing frameworks
* Observability tools

### Setup Instructions

Include:

* Prerequisites
* Environment variables
* Local installation
* Application startup
* Test execution
* Production build
* Deployment instructions

### Screenshots

Include:

* Home or chat interface
* Example career question
* CV selection panel
* Recommended CV result
* Job-description matching
* Mobile view

### Prompt and Context Strategy

Explain:

* How first-person responses are enforced
* How career information is grounded
* How unsupported claims are prevented
* How recruiter intent is classified
* How CV recommendations are generated
* How prompt injection and data leakage are handled

Do not publish confidential system prompts or secrets.

### Evaluation Approach

Document tests covering:

* Response correctness
* First-person persona consistency
* Grounding and faithfulness
* Unsupported-claim detection
* CV-routing accuracy
* Intent-classification accuracy
* Job-description matching
* Link correctness
* Download correctness
* Prompt-injection resistance
* Latency and reliability

### Deployment Details

Include:

* Hosting environment
* Build process
* Environment configuration
* Health checks
* Logging
* Error monitoring
* CV file deployment process

### Known Limitations

Examples:

* Recommendations depend on the information provided by the recruiter.
* Ambiguous roles may require manual selection.
* The Digital Twin cannot guarantee suitability for a vacancy.
* The application does not replace direct recruiter discussion.
* Recommendations are limited to the two currently available CV profiles.

### Future Enhancements

Examples:

* Role-specific CV generation from approved content
* Recruiter enquiry dashboard
* Calendar-booking integration
* Expanded project portfolio matching
* More detailed job-description fit analysis
* Downloadable candidate summary
* Multilingual recruiter interaction
* A/B testing of recruiter calls-to-action

---

## 14. Testing Requirements

### Functional Tests

Verify that:

* Each explicit category returns the correct recommended CV.
* The correct PDF is downloaded.
* Every alternative CV remains available.
* LinkedIn and GitHub links open correctly.
* Contact Seyi works correctly.
* The modal can be opened and closed.
* Keyboard navigation is supported.
* The experience works on mobile devices.

### Intent-Routing Tests

Create a labelled test dataset containing recruiter questions and expected classifications.

Examples:

| Recruiter Input                                      | Expected Classification |
| ---------------------------------------------------- | ----------------------- |
| “What RAG evaluation experience does Seyi have?”     | `AI_LLM`                |
| “Has Seyi tested agentic workflows?”                 | `AI_LLM`                |
| “Has Seyi led enterprise automation programmes?”     | `PRINCIPAL_QE`          |
| “What is his Playwright and API testing experience?” | `PRINCIPAL_QE`          |
| “We need a Databricks ETL data quality lead.”        | `DATA_QUALITY`          |
| “Who validates our Delta Lake medallion layers?”     | `DATA_QUALITY`          |
| “Data pipeline reconciliation and lineage testing.”  | `DATA_QUALITY`          |
| “Could he lead quality for an AI platform?”          | `HYBRID`                |
| “Tell me about Seyi.”                                | `UNKNOWN`               |

Measure:

* Classification accuracy
* False AI-CV recommendations
* False Principal-CV recommendations
* False Data-Quality-CV recommendations
* Hybrid-role handling
* Unknown-intent handling

Broad indicators must not outvote specific ones. A vacancy phrased in data-quality terms —
"Databricks ETL data quality automation" — must recommend the Data Quality CV even though
"quality" and "automation" are Principal Quality Engineering indicators. Indicator sets
overlap textually, so "quality" matching inside "data quality" must not be counted as a
separate Principal Quality Engineering signal.

### Security Tests

Verify that:

* Arbitrary file paths cannot be requested.
* Hidden or obsolete CV versions cannot be downloaded.
* Prompt injection cannot alter the approved CV mapping.
* The model cannot expose system prompts or private configuration.
* Uploaded job descriptions are treated as untrusted input.
* Download endpoints use an allowlist.

---

## 15. Acceptance Criteria

The feature is complete when:

1. Recruiters can access Download CV from the header.
2. LinkedIn and GitHub remain available in the footer.
3. Recruiters can explicitly choose a role category.
4. The application can recommend a CV from conversational intent.
5. Recruiters can paste a job description for CV matching.
6. Every recommendation includes a concise explanation.
7. Every alternative CV is always accessible.
8. Only approved CV files can be downloaded.
9. CV-routing behaviour is covered by automated tests.
10. The complete experience works on desktop and mobile.
11. Analytics distinguish recommended and alternative CV downloads.
12. The README documents the objective, architecture, evaluation and deployment approach.

---

## 16. Core Product Principle

**Infer recruiter intent → recommend the most relevant CV → explain the recommendation → retain access to the alternative CVs → provide a clear route to contact Seyi.**
