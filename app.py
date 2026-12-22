import streamlit as st
from pathlib import Path
from datetime import datetime
import os
import requests

from auth import init_db, authenticate, create_user, list_users, delete_user
from rag import ingest_file, answer_question, list_documents, delete_document, get_collection

BASE = Path(__file__).parent
UPLOAD_DIR = BASE / "data" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(
    page_title="Northstar | Enterprise Knowledge Assistant",
    page_icon="🔐",
    layout="wide",
    initial_sidebar_state="expanded",
)
init_db()

# ---- Session state ----
if "user" not in st.session_state:
    st.session_state.user = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "page" not in st.session_state:
    st.session_state.page = "Chat"

def sign_out():
    st.session_state.user = None
    st.session_state.messages = []
    st.session_state.page = "Chat"
    st.rerun()

def login_screen():
    left, center, right = st.columns([1, 1.2, 1])
    with center:
        st.markdown("<div style='text-align:center;font-size:42px'>🔐</div>", unsafe_allow_html=True)
        st.markdown("<h1 style='text-align:center'>Northstar Knowledge Assistant</h1>", unsafe_allow_html=True)
        st.markdown("<p style='text-align:center;color:#7b8494'>Private company knowledge, with role-based access.</p>", unsafe_allow_html=True)
        with st.container(border=True):
            st.subheader("Sign in")
            with st.form("login"):
                username = st.text_input("Username", placeholder="Enter your username")
                password = st.text_input("Password", type="password", placeholder="Enter your password")
                submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if submitted:
                account = authenticate(username.strip(), password)
                if account:
                    st.session_state.user = account
                    st.session_state.messages = []
                    st.rerun()
                else:
                    st.error("Username or password is incorrect.")
            st.caption("Accounts are created by your system administrator. Self-registration is disabled.")
        st.caption("Educational demonstration • Do not upload real confidential data without security approval.")

def render_tutorial():
    st.title("Project tutorial")
    st.write("Follow these steps to install, configure, run and demonstrate the chatbot on Windows 10/11.")
    st.info("You need Python 3.10+, Ollama, and this project folder. Use dummy documents for testing.")
    with st.expander("1. Install Python", expanded=True):
        st.markdown("""
1. Open [Python for Windows](https://www.python.org/downloads/windows/).
2. Download Python 3.12 (64-bit).
3. Run the installer and tick **Add Python to PATH**.
4. Choose **Install Now**.
5. Open Command Prompt and check:
```cmd
python --version
pip --version
```
""")
    with st.expander("2. Extract and open the project"):
        st.markdown("""
1. Extract the project ZIP.
2. Open Visual Studio Code.
3. Select **File → Open Folder** and choose `confidential_enterprise_chatbot`.
4. Select **Terminal → New Terminal**.
""")
    with st.expander("3. Create and activate a virtual environment"):
        st.markdown("""
In the VS Code PowerShell terminal, run:
```powershell
python -m venv .venv
.venv\\Scripts\\Activate.ps1
```
If PowerShell blocks activation, run this in the same terminal and activate again:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\\Scripts\\Activate.ps1
```
You should see `(.venv)` at the start of the terminal prompt.
""")
    with st.expander("4. Install the Python packages"):
        st.code("python -m pip install --upgrade pip\npip install -r requirements.txt", language="powershell")
        st.write("Wait for the installation to finish. The first install may take several minutes.")
    with st.expander("5. Install Ollama and download the AI model"):
        st.markdown("""
1. Install [Ollama for Windows](https://ollama.com/download).
2. Open a new terminal.
3. Download the default model:
```powershell
ollama pull llama3.2
```
4. Confirm it is installed:
```powershell
ollama list
```
Ollama normally runs in the background after installation. If needed, run `ollama serve` in a separate terminal.
""")
    with st.expander("6. Create the first administrator"):
        st.markdown("""
The first administrator is created from environment variables when the app first initializes its database. Choose a unique password of at least 12 characters.

PowerShell:
```powershell
$env:BOOTSTRAP_ADMIN_USERNAME="admin"
$env:BOOTSTRAP_ADMIN_PASSWORD="Choose-A-Long-Unique-Password"
```
Keep these variables in the same terminal that you use to launch Streamlit. If the database already has users, the bootstrap account is not recreated.
""")
    with st.expander("7. Start the website"):
        st.code("streamlit run app.py", language="powershell")
        st.write("Open the local address printed by Streamlit, usually http://localhost:8501.")
    with st.expander("8. Create accounts and upload documents"):
        st.markdown("""
1. Sign in as the administrator.
2. Open **User management** and create HR, Finance and Employee test accounts.
3. Open **Knowledge base**.
4. Upload a text-based PDF or TXT file.
5. Select the roles permitted to access it.
6. Select **Upload and index**.
7. Sign out and test with the appropriate user accounts.
""")
    with st.expander("9. Test role-based access"):
        st.markdown("""
Use harmless demo text, for example:
- `hr_only.txt`: “The fictional leave request form is HR-17.” Assign **HR only**.
- `employee_info.txt`: “The fictional staff portal is Northstar Desk.” Assign **Employee**.

Test:
- HR asks: “What is the leave request form?” It should find the HR document.
- Employee asks the same question. It should not retrieve HR-only text.
- Employee asks about the staff portal. It should find the employee document.
- Ask about something absent from allowed documents. The assistant should say it does not have enough information.
""")
    with st.expander("10. Stop and restart"):
        st.markdown("""
- Stop Streamlit with `Ctrl+C` in its terminal.
- Keep Ollama running while chatting.
- Restart the app with `streamlit run app.py`.
- The SQLite users database and Chroma vector database persist in the `data` folder.
""")
    with st.expander("Troubleshooting"):
        st.markdown("""
**`python` is not recognized:** reinstall Python and tick **Add Python to PATH**, then reopen the terminal.

**Streamlit command not found:** activate `.venv` and run `python -m pip install -r requirements.txt`, then `python -m streamlit run app.py`.

**Ollama connection error:** run `ollama list`; if needed, run `ollama serve` in another terminal and ensure `llama3.2` is downloaded.

**No readable PDF text:** the PDF may be scanned. Use a text-based PDF or OCR it using an approved tool before uploading.

**Port already in use:** run `streamlit run app.py --server.port 8502`.
""")
    st.warning("Production warning: this is an educational prototype, not a production-certified security system. Read the production checklist in README.md before using real company information.")

def render_chat(user):
    st.title("Knowledge assistant")
    st.caption(f"Signed in as **{user['username']}** · Role: **{user['role'].upper()}**")
    st.write("Ask questions about company information you are authorized to access.")
    for item in st.session_state.messages:
        with st.chat_message(item["role"]):
            st.markdown(item["content"])
            if item.get("sources"):
                with st.expander("Sources"):
                    for src in item["sources"]:
                        st.write(f"• {src}")
    question = st.chat_input("Ask a question about an authorized company document...")
    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Searching your permitted documents..."):
                result = answer_question(question, user["role"])
            st.markdown(result["answer"])
            if result.get("sources"):
                with st.expander("Sources used"):
                    for src in result["sources"]:
                        st.write(f"• {src}")
        st.session_state.messages.append({
            "role": "assistant",
            "content": result["answer"],
            "sources": result.get("sources", []),
        })

def render_knowledge_base():
    st.title("Knowledge base")
    st.caption("Upload a document and select the roles allowed to retrieve its contents.")
    st.warning("Use synthetic or approved test documents only. Maximum upload size: 15 MB.")
    uploaded = st.file_uploader("Choose a PDF or TXT file", type=["pdf", "txt"])
    permitted = st.multiselect(
        "Who can access this document?",
        ["hr", "finance", "employee"],
        default=["employee"],
        format_func=lambda x: x.upper(),
    )
    if st.button("Upload and index document", type="primary", disabled=(uploaded is None)):
        if not permitted:
            st.error("Select at least one role.")
        elif uploaded.size > 15 * 1024 * 1024:
            st.error("File exceeds the 15 MB upload limit.")
        else:
            safe_name = Path(uploaded.name).name
            destination = UPLOAD_DIR / safe_name
            if destination.exists():
                from uuid import uuid4
                destination = UPLOAD_DIR / f"{destination.stem}_{uuid4().hex[:8]}{destination.suffix}"
            destination.write_bytes(uploaded.getvalue())
            try:
                chunk_count = ingest_file(destination, permitted)
                st.success(f"Indexed successfully: {chunk_count} role-specific chunks.")
            except Exception as exc:
                destination.unlink(missing_ok=True)
                st.error(f"Indexing failed: {exc}")
    st.divider()
    st.subheader("Indexed documents")
    docs = list_documents()
    if not docs:
        st.info("No documents have been indexed yet.")
    else:
        for doc in docs:
            col1, col2, col3 = st.columns([3, 3, 1])
            col1.write(f"**{doc['source']}**")
            col2.write(", ".join(role.upper() for role in doc["roles"]) or "Admin only")
            if col3.button("Delete", key=f"delete_{doc['source']}"):
                delete_document(doc["source"])
                # Remove the local upload file only if its name matches the indexed source.
                local = UPLOAD_DIR / doc["source"]
                if local.exists():
                    local.unlink()
                st.success("Document removed from the vector index.")
                st.rerun()

def render_users():
    st.title("User management")
    st.caption("Create accounts for employees. Public self-registration is disabled.")
    with st.form("new_account", clear_on_submit=True):
        username = st.text_input("Username")
        password = st.text_input("Temporary password (minimum 12 characters)", type="password")
        role = st.selectbox("Role", ["employee", "hr", "finance", "admin"])
        submit = st.form_submit_button("Create account", type="primary")
    if submit:
        try:
            create_user(username.strip(), password, role)
            st.success(f"Account created for {username}.")
        except ValueError as exc:
            st.error(str(exc))
    st.divider()
    st.subheader("Existing accounts")
    for account in list_users():
        a, b, c = st.columns([3, 2, 1])
        a.write(f"**{account['username']}**")
        b.write(account["role"].upper())
        if account["username"] != st.session_state.user["username"]:
            if c.button("Delete", key=f"user_{account['username']}"):
                delete_user(account["username"])
                st.rerun()
        else:
            c.caption("Current")

def render_status():
    st.title("System status")
    st.write("Basic checks for the local demonstration environment.")
    try:
        get_collection()
        st.success("ChromaDB collection: accessible")
    except Exception as exc:
        st.error(f"ChromaDB: {exc}")
    ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
    model = os.getenv("OLLAMA_MODEL", "llama3.2")
    try:
        response = requests.get(f"{ollama_url}/api/tags", timeout=3)
        response.raise_for_status()
        models = [m.get("name", "") for m in response.json().get("models", [])]
        st.success("Ollama service: reachable")
        st.write(f"Configured model: `{model}`")
        if any(m == model or m.startswith(model + ":") for m in models):
            st.success("Configured model is available.")
        else:
            st.warning(f"Model `{model}` was not found. Run `ollama pull {model}`.")
    except Exception:
        st.error("Ollama service is not reachable. Start Ollama and check its local service.")
    st.caption("A green status check does not constitute a security audit.")

# ---- Main routing ----
if st.session_state.user is None:
    login_screen()
    st.stop()

user = st.session_state.user
with st.sidebar:
    st.markdown("## 🔐 Northstar")
    st.caption("Enterprise knowledge assistant")
    st.write(f"**{user['username']}**")
    st.markdown(f"`{user['role'].upper()}`")
    st.divider()
    pages = ["Chat", "Tutorial", "System status"]
    if user["role"] == "admin":
        pages += ["Knowledge base", "User management"]
    page = st.radio("Navigation", pages, index=pages.index(st.session_state.page) if st.session_state.page in pages else 0)
    st.session_state.page = page
    st.divider()
    if st.button("New chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    if st.button("Sign out", use_container_width=True):
        sign_out()
    st.caption("Access permissions are enforced during retrieval.")

if page == "Chat":
    render_chat(user)
elif page == "Tutorial":
    render_tutorial()
elif page == "System status":
    render_status()
elif page == "Knowledge base" and user["role"] == "admin":
    render_knowledge_base()
elif page == "User management" and user["role"] == "admin":
    render_users()
else:
    st.error("You are not authorized to access this page.")
