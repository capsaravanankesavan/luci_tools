# Python Virtual Environment Management Guide

## 1. Creating Virtual Environments

### Basic Creation
```bash
# Create a virtual environment named 'venv'
python3 -m venv venv

# Create with a specific name
python3 -m venv .venv

# Create with a specific Python version
python3.12 -m venv .venv
```

### Best Practices
- Use `.venv` (hidden) or `venv` as the name
- Create it in the project root directory
- Add to `.gitignore` to avoid committing it

## 2. Activating/Deactivating

### macOS/Linux
```bash
# Activate
source .venv/bin/activate

# Deactivate
deactivate
```

### Windows
```bash
# Activate
.venv\Scripts\activate

# Deactivate
deactivate
```

### Check if Activated
```bash
# Check which Python is being used
which python3

# Check if VIRTUAL_ENV is set
echo $VIRTUAL_ENV
```

## 3. Managing Dependencies

### Install Packages
```bash
# Install a single package
pip install requests

# Install from requirements.txt
pip install -r requirements.txt

# Install in development mode
pip install -e .
```

### Save Dependencies
```bash
# Generate requirements.txt
pip freeze > requirements.txt

# Or use pipreqs (only project imports)
pip install pipreqs
pipreqs . --force
```

### Update Dependencies
```bash
# Update a specific package
pip install --upgrade requests

# Update all packages
pip list --outdated
pip install --upgrade $(pip list --outdated | awk 'NR>2 {print $1}')
```

## 4. Virtual Environment Management Tools

### Built-in (venv)
- ✅ Included with Python 3.3+
- ✅ Simple and lightweight
- ❌ No project management features

### virtualenv (older, more features)
```bash
pip install virtualenv
virtualenv venv
```

### pipenv (combines pip + venv)
```bash
pip install pipenv
pipenv install requests
pipenv shell
```

### poetry (modern dependency management)
```bash
pip install poetry
poetry init
poetry add requests
poetry shell
```

### conda (for data science)
```bash
conda create -n myenv python=3.12
conda activate myenv
```

## 5. Project Structure Best Practices

```
project/
├── .venv/              # Virtual environment (gitignored)
├── requirements.txt    # Production dependencies
├── requirements-dev.txt # Development dependencies
├── .gitignore         # Should include .venv/
└── src/
    └── ...
```

### .gitignore Example
```
.venv/
venv/
env/
*.pyc
__pycache__/
```

## 6. Common Workflows

### Setting Up a New Project
```bash
# 1. Create project directory
mkdir myproject && cd myproject

# 2. Create virtual environment
python3 -m venv .venv

# 3. Activate it
source .venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Start coding!
```

### Working on Existing Project
```bash
# 1. Navigate to project
cd /path/to/project

# 2. Activate virtual environment
source .venv/bin/activate

# 3. Verify it's active (should show .venv path)
which python3

# 4. Run your scripts
python3 script.py
```

### Sharing a Project
```bash
# 1. Generate requirements.txt
pip freeze > requirements.txt

# 2. Commit requirements.txt (NOT .venv/)
git add requirements.txt
git commit -m "Add requirements.txt"

# 3. Others can recreate:
#    python3 -m venv .venv
#    source .venv/bin/activate
#    pip install -r requirements.txt
```

## 7. Troubleshooting

### Virtual Environment Not Found
```bash
# Recreate if corrupted
rm -rf .venv
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Wrong Python Version
```bash
# Remove and recreate with correct version
rm -rf .venv
python3.12 -m venv .venv
source .venv/bin/activate
```

### Packages Not Found After Activation
```bash
# Verify you're using venv's pip
which pip
# Should show: /path/to/.venv/bin/pip

# Reinstall packages
pip install -r requirements.txt
```

### Multiple Virtual Environments
```bash
# List all venvs in a directory
find . -type d -name "venv" -o -name ".venv"

# Use specific venv
source /path/to/specific/.venv/bin/activate
```

## 8. For Your Current Project

### Current Setup
- Virtual environment: `/Users/saravanankesavan/sara/wscursor/tools/luci_tools/.venv`
- Python version: 3.12.1
- Project location: `/Users/saravanankesavan/sara/wscursor/tools/luci_tools/nightly/expiry_test/`

### Activate from expiry_test directory
```bash
cd /Users/saravanankesavan/sara/wscursor/tools/luci_tools/nightly/expiry_test
source ../../.venv/bin/activate
python3 create_and_issue_coupon.py
```

### Or run directly without activation
```bash
cd /Users/saravanankesavan/sara/wscursor/tools/luci_tools/nightly/expiry_test
../../.venv/bin/python3 create_and_issue_coupon.py
```

## 9. Advanced Tips

### Create Activation Script
Create `activate.sh` in project root:
```bash
#!/bin/bash
source .venv/bin/activate
```

### Use direnv (auto-activate)
```bash
# Install direnv
brew install direnv

# Create .envrc in project root
echo "source .venv/bin/activate" > .envrc
direnv allow
```

### Virtual Environment in Different Location
```bash
# Create venv elsewhere, but use it for project
python3 -m venv ~/venvs/myproject
source ~/venvs/myproject/bin/activate
```

