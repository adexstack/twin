# Career Digital Twin

A Gradio chatbot that represents Seyi Adedokun's professional background. It
uses OpenAI, a curated career summary, and an exported LinkedIn profile to
answer career-related questions.

## Current implementation

- `app.py` runs the Gradio chat interface using `gpt-5.4-mini`.
- `context.py` builds the system prompt from `summary.txt` and `linkedin.pdf`.
- `tools.py` records contact requests and unanswered questions through Pushover.
- `styles.py` contains the custom theme, example questions, CSS, and JavaScript.

Responses currently return after the full model completion is received.

## Setup

Install dependencies:

```bash
uv sync
```

Create a `.env` file:

```dotenv
OPENAI_API_KEY=your_openai_api_key
PUSHOVER_USER=your_pushover_user_key
PUSHOVER_TOKEN=your_pushover_app_token
```

Run the app:

```bash
uv run python app.py
```

The project is deployed on Render.
