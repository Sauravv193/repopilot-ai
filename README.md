RepoPilot AI
An Intelligent AI Software Engineering Assistant
PROJECT OVERVIEW
RepoPilot AI is a full-stack AI-powered software engineering assistant designed to help developers understand, analyze, review, test, and improve existing codebases.
The application combines Large Language Models, repository indexing, semantic search, structured code reviews, automated unit test generation, isolated test execution, agentic workflows, and approval-based code patching in a unified development environment.
Built with React, TypeScript, Python, FastAPI, LangGraph, Google Gemini, and Qdrant, RepoPilot AI brings multiple software engineering workflows together through an intelligent developer interface.
PROJECT FEATURES
1. Repository Understanding
- Connect and explore code repositories.
- Browse repository files and directories.
- Retrieve individual source file contents.
- Process source code through chunking.
- Ask natural language questions about a codebase.
- Retrieve relevant code context using semantic search.
- Provide source references for repository-related answers.
2. AI-Powered Code Review
- Analyze source code using Google Gemini.
- Generate structured code review reports.
- Identify potential bugs and code quality issues.
- Highlight areas that require improvement.
- Present review findings through an interactive frontend.
3. Automated Unit Test Generation
- Generate unit tests using AI.
- Support Python and Java test generation.
- Review and edit generated tests before execution.
- Execute generated tests in isolated Docker environments.
- Display execution results and test output.
4. Isolated Test Execution
- Python test execution using pytest.
- Java test execution using Java 17 and JUnit 5.
- Docker-based execution environments.
- Configurable execution timeouts and resource limits.
- Restricted network access during test execution.
- Captured test output and execution status.
5. AI-Powered Patch Assistance
- Describe code modifications using natural language.
- Generate proposed code replacements.
- Display proposed changes through unified diffs.
- Review changes before applying them.
- Require explicit approval before patch application.
- Validate original file hashes to detect outdated changes.
- Apply approved modifications through controlled file replacement.
6. Semantic Repository Search
- Divide source code into manageable chunks.
- Generate embeddings using Google's embedding API.
- Store vector representations in Qdrant.
- Retrieve relevant code through semantic similarity.
- Provide contextual information for repository question answering.
7. Agentic AI Workflow
- LangGraph-based workflow orchestration.
- Repository question-answering workflows.
- Code review workflows.
- Automated test generation workflows.
- Integration of multiple AI capabilities through coordinated execution.
SYSTEM ARCHITECTURE
The system follows a modular frontend and backend architecture.
Frontend Layer
React and TypeScript provide the developer interface. Axios communicates with the backend through HTTP requests.
Backend Layer
FastAPI manages API requests and coordinates repository processing, AI services, semantic search, code review, test generation, patch operations, and agent workflows.
Repository Processing Layer
Repository readers retrieve source files. Chunking and indexing components prepare source code for semantic retrieval.
AI Processing Layer
Google Gemini handles repository question answering, code review, unit test generation, and code patch proposals.
Vector Database Layer
Qdrant stores repository embeddings and supports semantic retrieval of relevant code sections.
Agent Layer
LangGraph coordinates AI-powered workflows and connects repository understanding, code review, and test generation capabilities.
Execution Layer
Docker provides isolated environments for Python and Java test execution.
ARCHITECTURE DIAGRAM
The complete system architecture diagram is available in the following PDF.
[View System Architecture](docs/RepoPilot_AI_Architecture.pdf)
TECHNOLOGY STACK
Frontend
React
TypeScript
Vite
Tailwind CSS
Axios
Backend
Python
FastAPI
Pydantic
LangGraph
Artificial Intelligence
Google Gemini API
Gemini Embedding API
Large Language Models
Retrieval-Augmented Generation
Repository Processing and Storage
Repository File Reader
Code Chunking
Qdrant Vector Database
Semantic Search
Testing and Executionpdf
Docker
pytest
Java 17
JUnit 5
Development Tools
Git
GitHub
Visual Studio Code
Python Virtual Environments
Node.js
npm
APPLICATION WORKFLOW
1. The developer opens the RepoPilot AI frontend.
2. A repository accessible to the backend is selected.
3. The backend reads and processes repository files.
4. Repository code can be indexed for semantic retrieval.
5. The developer selects an AI feature or asks a question.
6. The backend retrieves relevant code context when required.
7. Google Gemini processes the request.
8. The frontend displays the generated response.
9. Developers can generate and execute tests.
10. Developers can review proposed code changes and explicitly approve patch application.
INSTALLATION AND SETUP
Prerequisites
Python 3.12 or later
Node.js and npm
Git
Docker Desktop
Google Gemini API key
Qdrant instance and connection details
1. Clone the Repository
git clone https://github.com/Sauravv193/repopilot-ai.git
cd repopilot-ai
2. Set Up the Backend
Create a Python virtual environment.
python -m venv .venv
Activate it using PowerShell.
.venv\Scripts\Activate.ps1
Install the dependencies.
python -m pip install --upgrade pip
pip install -r requirements.txt
3. Configure Environment Variables
Create a .env file in the project root.
Configure the required Google Gemini API credentials and Qdrant connection settings using the environment variable names expected by the application.
Never commit API keys or other confidential credentials to GitHub.
4. Start the Backend
uvicorn app.main:app --reload
Backend URL:
http://127.0.0.1:8000
API Documentation:
http://127.0.0.1:8000/docs
5. Set Up the Frontend
Open another terminal.
cd frontend
npm install
6. Start the Frontend
npm run dev
Frontend URL:
http://localhost:5173
DOCKER TEST EXECUTION
Docker Desktop is required for isolated test execution.
The application uses separate Docker environments for Python and Java testing.
Python testing uses pytest.
Java testing uses Java 17 and JUnit 5.
The runner applies execution timeouts, resource limits, restricted network access, and temporary workspaces.
Build the required runner images using the Dockerfiles and image names configured in the project.
TESTING AND VERIFICATION
The following results were verified during local development.
Backend test suite: 64 tests passed.
Test runner unit tests: 6 tests passed.
Python Docker runner smoke test: Passed.
Java Docker runner smoke test: Passed.
Frontend TypeScript compilation: Passed.
Frontend production build: Passed.
API ENDPOINTS
Repository Endpoints
GET /repository/files
GET /repository/file
GET /repository/contents
POST /repository/ask
POST /repository/chunks
POST /repository/embed
POST /repository/store-embeddings
POST /repository/search
POST /repository/review
POST /repository/review-file
AI Endpoints
POST /ai/explain
POST /ai/review
POST /ai/review-structured
POST /ai/generate-tests
POST /ai/run-tests
POST /ai/generate-patch
POST /ai/apply-patch
Agent Endpoint
POST /agent/run
Health Endpoints
GET /
GET /health
PROJECT STRUCTURE
repopilot-ai/
    app/
        agent/
        main.py
        Repository processing modules
        AI service modules
        Test runner modules
    frontend/
        src/
        package.json
    tests/
    docs/
        RepoPilot_AI_Architecture.pdf
    requirements.txt
    README.md
FUTURE DEVELOPMENT
- GitHub repository integration.
- Repository ZIP upload support.
- Expanded multi-language code analysis.
- Improved repository indexing and incremental updates.
- Advanced code review and evaluation.
- More comprehensive automated testing.
- Expanded agentic software engineering workflows.
- Enhanced developer experience.
- Production deployment and monitoring.
PROJECT GOAL
RepoPilot AI aims to create an intelligent software engineering environment where developers can understand existing codebases, identify potential issues, generate tests, search source code semantically, and improve code through AI-assisted modifications.
By combining repository intelligence, generative AI, agentic workflows, and controlled code execution, the project explores how AI can assist developers throughout the software engineering lifecycle.
AUTHOR
Saurav Kumar Singh
GitHub:
https://github.com/Sauravv193
LinkedIn:
https://www.linkedin.com/in/saurav-kumar-singh-511024252/
