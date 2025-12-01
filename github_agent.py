import os
import argparse
from github import Github, Auth
from git import Repo, InvalidGitRepositoryError
from dotenv import load_dotenv

# Constants for file handling
LARGE_FILE_THRESHOLD = 100 * 1024 * 1024  # 100 MB
CHUNK_SIZE = 95 * 1024 * 1024             # 95 MB

def authenticate_github(token):
    """Handles GitHub authentication using the provided token."""
    auth = Auth.Token(token)
    g = Github(auth=auth)
    user = g.get_user()
    print(f"Authenticated as: {user.login}")
    return user

def get_or_create_repo(user, repo_name, private=True):
    """
    Attempts to create a new repository. If it already exists, 
    it gracefully links to the existing one.
    """
    try:
        print(f"Creating GitHub repository: {repo_name} (Private: {private})...")
        repo = user.create_repo(repo_name, private=private, auto_init=False)
        print(f"Repository created: {repo.html_url}")
        return repo
    except Exception as e:
        # Handle cases where the repo already exists
        if "name already exists" in str(e) or "422" in str(e):
            print(f"Repository '{repo_name}' already exists. Linking to it...")
            try:
                return user.get_repo(repo_name)
            except:
                # GitHub sometimes sanitizes names (spaces to hyphens), so let's try that
                sanitized_name = repo_name.replace(' ', '-')
                return user.get_repo(sanitized_name)
        else:
            raise e

def init_local_git(project_path, remote_url):
    """
    Initializes the local git repository and sets up the remote origin.
    """
    try:
        local_repo = Repo(project_path)
        print("Found existing git repository.")
    except InvalidGitRepositoryError:
        print("Initializing new git repository...")
        local_repo = Repo.init(project_path)
    
    # Update or create the 'origin' remote
    if 'origin' in [r.name for r in local_repo.remotes]:
        print("Updating existing remote 'origin'...")
        local_repo.delete_remote('origin')
    
    local_repo.create_remote('origin', remote_url)
    print(f"Remote 'origin' set to {remote_url}")
    return local_repo

def handle_large_files(project_path, local_repo=None):
    """
    Scans for files exceeding GitHub's size limit.
    Splits them into smaller chunks and ensures the original is ignored.
    """
    print("Checking for large files...")
    
    gitignore_path = os.path.join(project_path, ".gitignore")
    ignored_patterns = set()
    
    if os.path.exists(gitignore_path):
        with open(gitignore_path, "r") as f:
            ignored_patterns = set(line.strip() for line in f if line.strip())

    files_to_ignore = []
    
    for root, dirs, files in os.walk(project_path):
        if ".git" in dirs:
            dirs.remove(".git")
            
        for file in files:
            if ".part_" in file:
                continue
                
            file_path = os.path.join(root, file)
            try:
                if os.path.getsize(file_path) > LARGE_FILE_THRESHOLD:
                    rel_path = os.path.relpath(file_path, project_path)
                    
                    if rel_path in ignored_patterns or f"/{rel_path}" in ignored_patterns:
                        continue

                    print(f"Large file found: {rel_path}. Splitting into chunks...")
                    split_file(file_path, root, file)
                    
                    files_to_ignore.append(rel_path)
                    
                    # Ensure the large file isn't tracked by git
                    if local_repo:
                        untrack_file(local_repo, rel_path)

            except OSError:
                pass

    if files_to_ignore:
        update_gitignore(gitignore_path, files_to_ignore)

def split_file(file_path, root, filename):
    """Helper to split a large file into chunks."""
    part_num = 0
    with open(file_path, 'rb') as src:
        while True:
            chunk = src.read(CHUNK_SIZE)
            if not chunk:
                break
            part_num += 1
            part_name = f"{filename}.part_{part_num:03d}"
            part_path = os.path.join(root, part_name)
            
            if not os.path.exists(part_path) or os.path.getsize(part_path) != len(chunk):
                with open(part_path, 'wb') as dest:
                    dest.write(chunk)
                print(f"  Created chunk: {part_name}")

def untrack_file(local_repo, rel_path):
    """Helper to remove a file from git tracking if it exists."""
    try:
        local_repo.git.rm("--cached", rel_path)
        print(f"Untracked original file: {rel_path}")
        # Try to amend the previous commit if the file was just added
        local_repo.git.commit("--amend", "--no-edit")
    except:
        pass

def update_gitignore(gitignore_path, files):
    """Appends new rules to .gitignore."""
    with open(gitignore_path, "a") as f:
        f.write("\n# Large files split by GitHub Agent\n")
        for file in files:
            f.write(f"{file}\n")
    print(f"Added {len(files)} large files to .gitignore.")

def generate_default_gitignore(project_path):
    """
    Creates a smart .gitignore based on the project's contents.
    """
    gitignore_path = os.path.join(project_path, ".gitignore")
    print("Generating optimized .gitignore...")
    
    extensions = set()
    for root, _, files in os.walk(project_path):
        for file in files:
            _, ext = os.path.splitext(file)
            if ext:
                extensions.add(ext.lower())

    # Base rules that apply to almost every project
    rules = [
        ".DS_Store", "Thumbs.db", ".env", ".vscode/", ".idea/"
    ]
    
    # Language-specific rules
    if ".py" in extensions:
        rules.extend(["__pycache__/", "*.py[cod]", "venv/", ".venv/", "env/", "*.so", ".ipynb_checkpoints/"])
    
    if any(ext in extensions for ext in [".js", ".ts", ".jsx", ".tsx"]):
        rules.extend(["node_modules/", "dist/", "coverage/", ".next/"])
    
    if ".java" in extensions:
        rules.extend(["*.class", "*.log", "target/"])
        
    if any(ext in extensions for ext in [".c", ".cpp"]):
        rules.extend(["*.o", "*.exe"])

    with open(gitignore_path, "w") as f:
        f.write("\n".join(rules))
    
    print(f"Created .gitignore with {len(rules)} rules.")

def push_to_github(local_repo):
    """
    Stages files, commits, and pushes to the remote repository.
    """
    print("Staging files...")
    local_repo.git.add(A=True)
    
    # Double-check for large files in the staging area just in case
    staged_files = local_repo.git.diff("--cached", "--name-only").splitlines()
    for file in staged_files:
        # Simple check to avoid pushing massive files by accident
        try:
            if os.path.exists(file) and os.path.getsize(file) > LARGE_FILE_THRESHOLD:
                print(f"Warning: Large file '{file}' detected in staging. Unstaging...")
                local_repo.git.reset("HEAD", file)
        except:
            pass

    if local_repo.is_dirty() or local_repo.untracked_files:
        print("Committing changes...")
        local_repo.index.commit("Initial commit by Vedant Kudalkar")
        
        print("Pushing to GitHub...")
        local_repo.git.push("--set-upstream", "origin", local_repo.active_branch.name)
        print("Successfully pushed project!")
    else:
        print("No changes to commit.")

def main():
    load_dotenv()
    
    parser = argparse.ArgumentParser(description="Automate GitHub repository creation and push.")
    parser.add_argument("path", help="Path to the local project directory")
    parser.add_argument("--name", help="Name of the repository (defaults to folder name)")
    parser.add_argument("--public", action="store_true", help="Make repository public (default is private)")
    
    args = parser.parse_args()
    project_path = os.path.abspath(args.path)
    
    if not os.path.exists(project_path):
        print(f"Error: Directory '{project_path}' does not exist.")
        return

    token = os.getenv("GITHUB_TOKEN")
    if not token:
        print("Error: GITHUB_TOKEN is missing. Please check your .env file.")
        return

    # Main execution flow
    repo_name = args.name if args.name else os.path.basename(project_path)
    
    generate_default_gitignore(project_path)
    
    user = authenticate_github(token)
    github_repo = get_or_create_repo(user, repo_name, private=not args.public)
    
    local_repo = init_local_git(project_path, github_repo.clone_url)
    
    handle_large_files(project_path, local_repo)
    
    push_to_github(local_repo)

if __name__ == "__main__":
    main()
