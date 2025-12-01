# GitHub Automation Agent

A powerful Python CLI tool designed to streamline the process of initializing local projects and pushing them to GitHub. It handles repository creation, authentication, smart `.gitignore` generation, and large file management in a single command.

## 🚀 Features

- **One-Command Deployment**: Automates `git init`, remote repository creation, linking, committing, and pushing.
- **Smart .gitignore**: Scans your project files (Python, Node.js, Java, etc.) and automatically generates a tailored `.gitignore` file to exclude system files, secrets, and build artifacts.
- **Large File Handling**: Automatically detects files larger than 100MB (GitHub's limit), splits them into smaller chunks, and ignores the original file to prevent push rejections.
- **Safety First**: Defaults to creating **Private** repositories to keep your code secure. Checks for sensitive files like `.env` before pushing.
- **Idempotent**: Can be run on existing repositories to link them to GitHub or update the remote.

## 🛠️ Prerequisites

- Python 3.x
- A GitHub Personal Access Token (Classic) with `repo` permissions.

## 📦 Installation

1. **Clone this repository** (or download the script):
   ```bash
   git clone <this-repo-url>
   cd github-agent
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
   *Dependencies: `PyGithub`, `GitPython`, `python-dotenv`*

3. **Configure Environment**:
   Create a `.env` file in the same directory as the script and add your GitHub token:
   ```env
   GITHUB_TOKEN=your_github_token_here
   ```

## 💻 Usage

Run the script by providing the path to your project folder:

```bash
python github_agent.py "C:\path\to\your\project"
```

### Options

| Flag | Description |
|------|-------------|
| `--name <name>` | Specify a custom name for the GitHub repository (defaults to folder name). |
| `--public` | Create a **Public** repository (default is Private). |

### Examples

**Basic (Private Repo):**
```bash
python github_agent.py ./my-new-app
```

**Public Repo with Custom Name:**
```bash
python github_agent.py ./my-new-app --name "awesome-app-v1" --public
```

## 🔍 How It Works

1. **Authentication**: Verifies your `GITHUB_TOKEN`.
2. **Preparation**: Scans the target folder and generates a `.gitignore` based on the file types found (e.g., ignores `node_modules` if `.js` files exist).
3. **Repo Creation**: Creates the repository on GitHub via API. If it exists, it links to it.
4. **Large File Check**: Scans for files >100MB. If found, splits them into parts (e.g., `data.csv.part_001`) and ignores the original.
5. **Git Operations**: Initializes git, adds files, commits, and pushes to the new remote.
