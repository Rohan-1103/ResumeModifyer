# **PART B — TECHNICAL ARCHITECTURE**

## **19. Finalized technology stack**

### **19.1 Frontend**

| Technology            | Responsibility                 |
| --------------------- | ------------------------------ |
| Next.js               | Application framework          |
| React                 | Component architecture         |
| TypeScript            | Type-safe frontend development |
| Tailwind CSS          | Styling                        |
| shadcn/ui             | Accessible UI components       |
| Lucide React          | Icons                          |
| Tiptap / ProseMirror  | Structured document editing    |
| Zustand               | Client-side workspace state    |
| TanStack Query        | Server state and API caching   |
| PDF.js                | PDF rendering                  |
| Zod                   | Frontend schema validation     |
| Vitest                | Unit testing                   |
| React Testing Library | Component testing              |
| Playwright            | End-to-end testing             |

### **19.2 Backend**

| Technology                      | Responsibility                          |
| ------------------------------- | --------------------------------------- |
| Python                          | Primary backend language                |
| FastAPI                         | REST API                                |
| Pydantic                        | Data and AI output validation           |
| SQLAlchemy                      | ORM                                     |
| Alembic                         | Database migrations                     |
| PostgreSQL                      | Persistent session and workflow state   |
| PyMuPDF                         | PDF extraction and layout analysis      |
| pdfplumber                      | Supplementary PDF extraction            |
| python-docx                     | DOCX extraction and generation          |
| defusedxml / secure XML parsing | XML security                            |
| Tesseract                       | Conditional OCR fallback                |
| Sentence Transformers           | Local semantic matching                 |
| LanguageTool                    | Grammar and spelling analysis           |
| Playwright Chromium             | Server-side PDF rendering               |
| HTTPX                           | Asynchronous provider API communication |
| pytest                          | Unit and integration testing            |
| pytest-cov                      | Coverage measurement                    |
| Ruff                            | Python linting                          |
| mypy                            | Static type checking                    |

### **19.3 Infrastructure**

| Technology                     | Responsibility                |
| ------------------------------ | ----------------------------- |
| Docker                         | Containerization              |
| Docker Compose                 | Local development             |
| GitHub Actions                 | CI/CD                         |
| Persistent file storage        | Temporary resume files        |
| PostgreSQL-backed job queue    | Durable background processing |
| Structured application logging | Monitoring and debugging      |

Do not introduce Kubernetes, Redis, Celery, vector databases or independently deployed microservices unless demonstrated requirements justify them.

## **20. System architecture**

All engines are logical modules within a modular monolith. Document processing and background workers may run in separate processes using the same codebase.

## **21. Free AI inference architecture**

### **21.1 Supported providers**

The application must support configurable inference through the following providers.

| Provider                         | Intended role                                    |
| -------------------------------- | ------------------------------------------------ |
| Groq                             | Recommended initial primary provider             |
| OpenRouter                       | Alternative provider with explicitly free models |
| Hugging Face Inference Providers | Alternative hosted open-weight inference         |

Candidate model families include Llama, Qwen, Mistral and Gemma, subject to model licensing, provider availability, structured output capabilities and free-tier eligibility.

Specific model IDs must not be hardcoded into business logic.

Current model availability, free quotas and provider privacy policies must be verified during implementation. No provider should be assumed to offer unlimited free inference.

### **21.2 Provider selection criteria**

| Criterion                      | Priority  |
| ------------------------------ | --------- |
| Free inference eligibility     | Mandatory |
| Open-weight model availability | Mandatory |
| Structured JSON output quality | High      |
| Instruction following          | High      |
| Factual consistency            | High      |
| Context window                 | High      |
| Prompt injection resilience    | High      |
| Latency                        | Medium    |
| Rate limits                    | High      |
| Data retention policy          | Mandatory |
| Commercial usage permissions   | Mandatory |

### **21.3 AI provider interface**

```
from abc import ABC, abstractmethodfrom typing import TypeVarfrom pydantic import BaseModelT = TypeVar("T", bound=BaseModel)class AIProvider(ABC):    @abstractmethod    async def generate_structured(        self,        system_prompt: str,        input_data: dict,        response_schema: type[T],        temperature: float = 0.1,    ) -> T:        raise NotImplementedError    @abstractmethod    async def health_check(self) -> bool:        raise NotImplementedError
```

Provider implementations:

```
ai/
├── providers/
│   ├── base.py
│   ├── groq_provider.py
│   ├── openrouter_provider.py
│   └── huggingface_provider.py
├── provider_factory.py
├── inference_service.py
├── model_registry.py
├── retry_policy.py
├── quota_manager.py
├── token_manager.py
└── output_validator.py
```

### **21.4 Model registry**

Maintain an explicit registry of approved models.

```
{
  "provider": "groq",
  "model_id": "<verified-free-model-id>",
  "enabled": true,
  "free_tier_verified": true,
  "privacy_approved": true,
  "supports_structured_output": true,
  "max_output_tokens": 2048
}
```

The registry must not treat a configuration flag alone as proof that inference is free. Provider account settings, model pricing and available quota must also be checked.

For OpenRouter, restrict requests to verified free model routes. Disable automatic routing to paid models.

For Groq and Hugging Face, configure provider-side spending restrictions where available and enforce application-side quota limits.

### **21.5 Provider fallback**

\#chatgpt-mermaid-\_r_13e\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_13e\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_13e\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_13e\_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_13e\_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13e\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_13e\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_13e\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_13e\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_13e\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_13e\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_13e\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_13e\_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_13e\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_13e\_ p{margin:0;}#chatgpt-mermaid-\_r_13e\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13e\_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13e\_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13e\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_13e\_ .label text,#chatgpt-mermaid-\_r_13e\_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13e\_ .node rect,#chatgpt-mermaid-\_r_13e\_ .node circle,#chatgpt-mermaid-\_r_13e\_ .node ellipse,#chatgpt-mermaid-\_r_13e\_ .node polygon,#chatgpt-mermaid-\_r_13e\_ .node path{fill:rgb(19, 33, 54);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-\_r_13e\_ .rough-node .label text,#chatgpt-mermaid-\_r_13e\_ .node .label text,#chatgpt-mermaid-\_r_13e\_ .image-shape .label,#chatgpt-mermaid-\_r_13e\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_13e\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_13e\_ .rough-node .label,#chatgpt-mermaid-\_r_13e\_ .node .label,#chatgpt-mermaid-\_r_13e\_ .image-shape .label,#chatgpt-mermaid-\_r_13e\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_13e\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_13e\_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_13e\_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_13e\_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-\_r_13e\_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-\_r_13e\_ .edgeLabel{background-color:rgb(14, 14, 14);text-align:center;}#chatgpt-mermaid-\_r_13e\_ .edgeLabel p{background-color:rgb(14, 14, 14);}#chatgpt-mermaid-\_r_13e\_ .edgeLabel rect{opacity:0.5;background-color:rgb(14, 14, 14);fill:rgb(14, 14, 14);}#chatgpt-mermaid-\_r_13e\_ .labelBkg{background-color:rgba(14, 14, 14, 0.5);}#chatgpt-mermaid-\_r_13e\_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-\_r_13e\_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13e\_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13e\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_13e\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13e\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_13e\_ .icon-shape,#chatgpt-mermaid-\_r_13e\_ .image-shape{background-color:rgb(14, 14, 14);text-align:center;}#chatgpt-mermaid-\_r_13e\_ .icon-shape p,#chatgpt-mermaid-\_r_13e\_ .image-shape p{background-color:rgb(14, 14, 14);padding:2px;}#chatgpt-mermaid-\_r_13e\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_13e\_ .image-shape .label rect{opacity:0.5;background-color:rgb(14, 14, 14);fill:rgb(14, 14, 14);}#chatgpt-mermaid-\_r_13e\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_13e\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_13e\_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_13e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_13e\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_13e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_13e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13e\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_13e\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13e\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(153, 206, 255);}#chatgpt-mermaid-\_r_13e\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(153, 206, 255);}#chatgpt-mermaid-\_r_13e\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_13e\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_13e\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-width:1px;}#chatgpt-mermaid-\_r_13e\_ .node rect,#chatgpt-mermaid-\_r_13e\_ .node circle,#chatgpt-mermaid-\_r_13e\_ .node ellipse,#chatgpt-mermaid-\_r_13e\_ .node polygon,#chatgpt-mermaid-\_r_13e\_ .node path{fill:rgb(0, 40, 77);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_13e\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_13e\_ .mermaid-decision .label-container{fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_13e\_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_13e\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_13e\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}AI inference requestCheck quota and approvedmodel registryEligible free model?Return quota or availabilityerrorPrimary providerValid response?Schema and businessvalidationBounded retrySuccessful?Approved free fallbackavailable?Fallback providerValidation passed?Return structured resultNoYesYesNoYesNoYesNoYesNo

Fallback must remain disabled until an alternative provider has been approved for privacy and free-tier usage.

Never silently send resume data to a new provider or initiate paid inference.

### **21.6 AI usage optimization**

| Operation             | Implementation               |
| --------------------- | ---------------------------- |
| PDF/DOCX parsing      | Deterministic                |
| Demo JD processing    | Preprocessed                 |
| Custom JD extraction  | LLM                          |
| Section detection     | Rules, conditional LLM       |
| Skill normalization   | Taxonomy                     |
| Skill matching        | Deterministic                |
| Skill recommendations | Rules, conditional LLM       |
| Skill categorization  | Taxonomy, conditional LLM    |
| Summary generation    | LLM                          |
| Compatibility scoring | Deterministic and embeddings |
| ATS checks            | Deterministic and local NLP  |
| Approval processing   | Deterministic                |
| Document generation   | Deterministic                |

Target approximately 1–5 inference calls for a normal Mode A workflow and 2–6 for Mode B when using a custom JD, excluding retries and regeneration.

Demo JDs and unambiguous resume structures should require fewer calls.

### **21.7 Prompt specifications**

Maintain separate, version-controlled prompt templates.

```
prompts/
├── jd_extraction/
│   └── v1.txt
├── section_classification/
│   └── v1.txt
├── skill_categorization/
│   └── v1.txt
├── summary_generation/
│   └── v1.txt
└── claim_validation/
    └── v1.txt
```

Each prompt must define its objective, trusted instructions, untrusted input structure, allowed operations, prohibited operations, response schema and failure behaviour.

No prompt may authorize modification of protected content.

## **22. Deterministic workflow orchestration**

Implement the workflow using Python service functions and a persistent state machine.

Do not introduce autonomous agents or unnecessary multi-agent orchestration.

### **22.1 Workflow nodes**

| Node | Responsibility                 | Execution     |
| ---- | ------------------------------ | ------------- |
| N01  | Validate session and input     | Deterministic |
| N02  | Parse resume                   | Deterministic |
| N03  | Reconstruct document           | Deterministic |
| N04  | Identify resume sections       | Hybrid        |
| N05  | Extract JD requirements        | Hybrid        |
| N06  | Normalize skills               | Deterministic |
| N07  | Calculate initial score        | Deterministic |
| N08  | Generate ATS report            | Deterministic |
| N09  | Generate skill suggestions     | Hybrid        |
| N10  | Await user skill confirmation  | Human         |
| N11  | Determine modification mode    | Deterministic |
| N12  | Categorize confirmed skills    | Hybrid        |
| N13  | Generate summary if applicable | LLM           |
| N14  | Validate factual claims        | Hybrid        |
| N15  | Generate structured proposals  | Deterministic |
| N16  | Await user approval            | Human         |
| N17  | Apply approved patches         | Deterministic |
| N18  | Recalculate score              | Deterministic |
| N19  | Render document                | Deterministic |
| N20  | Validate and export            | Deterministic |

### **22.2 Workflow state model**

```
from enum import Enumclass WorkflowState(str, Enum):    CREATED = "created"    INPUT_PENDING = "input_pending"    PARSING = "parsing"    RECONSTRUCTION_REVIEW = "reconstruction_review"    INPUTS_READY = "inputs_ready"    ANALYZING = "analyzing"    AWAITING_SKILL_SELECTION = "awaiting_skill_selection"    SKILLS_CONFIRMED = "skills_confirmed"    GENERATING_CHANGES = "generating_changes"    AWAITING_APPROVAL = "awaiting_approval"    EDITING = "editing"    READY_FOR_EXPORT = "ready_for_export"    EXPORTING = "exporting"    COMPLETED = "completed"    FAILED = "failed"    EXPIRED = "expired"
```

Maintain independent resume and JD processing statuses because users may provide inputs in either order.

Failures must retain the last successful checkpoint.

### **22.3 Background job processing**

Long-running operations should be executed through a durable PostgreSQL-backed job queue.

Each job must contain:

- Job ID.
- Session ID.
- Workflow ID.
- Operation type.
- Input revision.
- Job status.
- Attempt count.
- Creation timestamp.
- Lease expiry.
- Completion timestamp.
- Sanitized error code.

Workers must use atomic job claiming, bounded retries and lease recovery.

Late results must be discarded if the associated session, resume, JD or workflow is no longer active.

## **23. Database architecture**

Use PostgreSQL with JSONB for structured document content and analysis results.

### **23.1 Entity relationships**

\#chatgpt-mermaid-\_r_13o\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_13o\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_13o\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_13o\_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_13o\_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13o\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_13o\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_13o\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_13o\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_13o\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_13o\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_13o\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_13o\_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_13o\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_13o\_ p{margin:0;}#chatgpt-mermaid-\_r_13o\_ .entityBox{fill:rgb(19, 33, 54);stroke:rgb(31, 78, 148);}#chatgpt-mermaid-\_r_13o\_ .relationshipLabelBox{fill:rgb(48, 48, 48);opacity:0.7;background-color:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_13o\_ .relationshipLabelBox rect{opacity:0.5;}#chatgpt-mermaid-\_r_13o\_ .labelBkg{background-color:rgba(48, 48, 48, 0.5);}#chatgpt-mermaid-\_r_13o\_ .edgeLabel{background-color:rgb(14, 14, 14);}#chatgpt-mermaid-\_r_13o\_ .edgeLabel .label rect{fill:rgb(14, 14, 14);}#chatgpt-mermaid-\_r_13o\_ .edgeLabel .label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13o\_ .edgeLabel .label{fill:rgb(31, 78, 148);font-size:14px;}#chatgpt-mermaid-\_r_13o\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_13o\_ .edge-pattern-dashed{stroke-dasharray:8,8;}#chatgpt-mermaid-\_r_13o\_ .node rect,#chatgpt-mermaid-\_r_13o\_ .node circle,#chatgpt-mermaid-\_r_13o\_ .node ellipse,#chatgpt-mermaid-\_r_13o\_ .node polygon{fill:rgb(19, 33, 54);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-\_r_13o\_ .relationshipLine{stroke:rgb(175, 175, 175);stroke-width:1px;fill:none;}#chatgpt-mermaid-\_r_13o\_ .marker{fill:none!important;stroke:rgb(175, 175, 175)!important;stroke-width:1;}#chatgpt-mermaid-\_r_13o\_ [data-look=neo].labelBkg{background-color:rgba(48, 48, 48, 0.5);}#chatgpt-mermaid-\_r_13o\_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_13o\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_13o\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_13o\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_13o\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13o\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_13o\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_13o\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}SESSIONSRESUMESJOB_DESCRIPTIONSWORKFLOWSPROPOSED_CHANGESSKILL_CONFIRMATIONSRESUME_ANALYSISGENERATION_JOBSEXPORT_FILESownsowns_customownsreferencestargetscontainsrecordscontainsexecutesproduces

The database may support multiple records structurally for future extensibility, but V1 must enforce one active resume and one active workflow per session.

### **23.2 Database tables**

| Table               | Important fields                                                                                |
| ------------------- | ----------------------------------------------------------------------------------------------- |
| sessions            | id, token_hash, created_at, last_activity_at, expires_at, status                                |
| resumes             | id, session_id, source_format, storage_key, original_cdm, working_cdm, revision, protected_hash |
| job_descriptions    | id, session_id, source_type, raw_description, structured_requirements, version                  |
| workflows           | id, session_id, resume_id, jd_id, mode, state, revision                                         |
| skill_confirmations | id, workflow_id, skill_id, confirmation_status, evidence_ids                                    |
| proposed_changes    | id, workflow_id, target_id, operation, original_value, proposed_value, status, revision         |
| resume_analysis     | id, workflow_id, initial_score, current_score, breakdown, ats_results                           |
| generation_jobs     | id, workflow_id, job_type, status, attempts, lease_expires_at                                   |
| export_files        | id, workflow_id, document_revision, format, storage_key, expires_at                             |
| ai_usage            | id, session_id, provider, model, token_counts, latency, status                                  |

### **23.3 Database constraints**

Enforce foreign keys, ownership relationships, atomic document revisions and unique active-resume/workflow constraints.

Demo JDs must not be deleted when anonymous sessions expire.

Custom JDs and all resume-related records must be deleted when their owning session is removed.

Future authentication should introduce a user ownership relationship without changing the core document and workflow engines.

## **24. API specification**

Base path:

```
/api/v1
```

### **24.1 Session APIs**

| Method | Endpoint     | Purpose                    |
| ------ | ------------ | -------------------------- |
| POST   | /sessions    | Create or restore session  |
| GET    | /sessions/me | Retrieve workspace state   |
| DELETE | /sessions/me | Reset and delete workspace |

### **24.2 Resume APIs**

| Method | Endpoint                                | Purpose                           |
| ------ | --------------------------------------- | --------------------------------- |
| POST   | /resumes/upload                         | Upload resume                     |
| PUT    | /resumes/current                        | Replace resume                    |
| GET    | /resumes/current                        | Retrieve current resume           |
| GET    | /resumes/current/original               | Retrieve original document        |
| GET    | /resumes/current/reconstruction         | Retrieve reconstructed document   |
| POST   | /resumes/current/confirm-reconstruction | Confirm reconstruction            |
| PATCH  | /resumes/current/document               | Apply validated editor operations |

### **24.3 Job description APIs**

| Method | Endpoint     | Purpose                     |
| ------ | ------------ | --------------------------- |
| GET    | /jds         | List predefined JDs         |
| GET    | /jds/        | Retrieve JD details         |
| POST   | /jds/custom  | Submit custom JD            |
| PUT    | /jds/current | Select or replace active JD |
| GET    | /jds/current | Retrieve active JD          |

### **24.4 Analysis and skill APIs**

| Method | Endpoint              | Purpose                       |
| ------ | --------------------- | ----------------------------- |
| POST   | /analysis             | Start resume–JD analysis      |
| GET    | /analysis/current     | Retrieve compatibility scores |
| GET    | /ats/report           | Retrieve ATS diagnostics      |
| GET    | /skills/suggestions   | Retrieve skill suggestions    |
| PUT    | /skills/confirmations | Confirm selected skills       |

### **24.5 Modification APIs**

| Method | Endpoint                  | Purpose                    |
| ------ | ------------------------- | -------------------------- |
| PUT    | /workflow/mode            | Set modification mode      |
| POST   | /modifications/generate   | Generate proposals         |
| GET    | /modifications            | Retrieve proposals         |
| PATCH  | /modifications/           | Approve, reject or edit    |
| POST   | /modifications/bulk       | Bulk approval or rejection |
| POST   | /modifications/regenerate | Regenerate section         |

### **24.6 Job and export APIs**

| Method | Endpoint           | Purpose                    |
| ------ | ------------------ | -------------------------- |
| GET    | /jobs/             | Retrieve processing status |
| POST   | /jobs//cancel      | Cancel eligible job        |
| GET    | /resumes/preview   | Retrieve rendered preview  |
| POST   | /exports           | Generate export            |
| GET    | /exports//download | Download authorized export |

### **24.7 Standard API response**

```
{
  "success": true,
  "data": {},
  "error": null,
  "meta": {
    "request_id": "request_uuid",
    "document_revision": 4
  }
}
```

### **24.8 Error codes**

| HTTP status | Application error          |
| ----------- | -------------------------- |
| 400         | INVALID_INPUT              |
| 401         | INVALID_SESSION            |
| 403         | ACCESS_DENIED              |
| 404         | RESOURCE_NOT_FOUND         |
| 409         | REVISION_CONFLICT          |
| 410         | SESSION_EXPIRED            |
| 413         | FILE_TOO_LARGE             |
| 415         | UNSUPPORTED_FILE_TYPE      |
| 422         | DOCUMENT_VALIDATION_FAILED |
| 429         | RATE_LIMIT_EXCEEDED        |
| 502         | AI_PROVIDER_ERROR          |
| 503         | AI_QUOTA_UNAVAILABLE       |
| 504         | PROCESSING_TIMEOUT         |

Error responses must not expose system prompts, raw provider errors containing personal data, stack traces or secrets.

## **25. Environment configuration**

```
# Application
APP_ENV=development
APP_NAME=ResumeModifier
API_VERSION=v1
LOG_LEVEL=INFO

# Database
DATABASE_URL=postgresql+asyncpg://user:password@localhost/resume_modifier

# Storage
TEMP_STORAGE_PATH=./storage/temp
MAX_RESUME_FILE_SIZE_MB=10
MAX_RESUME_PAGES=10
MAX_JD_CHARACTERS=30000

# Sessions
SESSION_INACTIVITY_TTL_HOURS=24
SESSION_ABSOLUTE_TTL_HOURS=72
SESSION_CLEANUP_INTERVAL_MINUTES=15
SESSION_COOKIE_NAME=resume_session

# AI provider
AI_PROVIDER=groq
AI_MODEL=
AI_FREE_ONLY=true

GROQ_API_KEY=
OPENROUTER_API_KEY=
HUGGINGFACE_API_KEY=

# AI fallback
AI_FALLBACK_ENABLED=false
AI_FALLBACK_PROVIDER=
AI_FALLBACK_MODEL=

# Inference controls
AI_TEMPERATURE=0.1
AI_TIMEOUT_SECONDS=45
AI_MAX_RETRIES=2
AI_MAX_OUTPUT_TOKENS=2048
AI_MAX_REQUESTS_PER_SESSION=20
AI_MAX_REGENERATIONS_PER_WORKFLOW=5

# Local NLP
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
OCR_ENABLED=true
OCR_LANGUAGE=eng

# Background jobs
JOB_MAX_ATTEMPTS=3
JOB_LEASE_SECONDS=120
MAX_CONCURRENT_AI_JOBS_PER_SESSION=1

# Security
ALLOWED_ORIGINS=http://localhost:3000
ENABLE_RATE_LIMITING=true
ENABLE_PII_REDACTION=true
```

The application must fail closed when no approved free model is configured.

Real secrets must never be committed to source control.

