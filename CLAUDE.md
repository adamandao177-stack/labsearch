# CLAUDE.md

This file provides guidance for AI assistants working in this repository.

## Project Overview

**labsearch** is an early-stage project. Based on available context (the project name and a referenced viscosity-interaction figure), it appears to be oriented toward laboratory or scientific search/analysis tooling — possibly for fluid mechanics or rheology data. No source code exists yet.

**Current state:** The repository contains only a `README.md`. All implementation is pending.

## Repository Structure

```
labsearch/
├── README.md       # Project title and preview image
└── CLAUDE.md       # This file
```

As the project grows, this file should be updated to reflect the actual structure.

## Git Workflow

- **Main branch:** `master`
- **Feature branches:** Create from `master` using descriptive names, e.g. `feat/search-api`, `fix/query-parser`
- **Claude branches:** Follow the pattern `claude/<description>-<session-id>`, e.g. `claude/claude-md-mm0vxb0u98iczsh0-2ZAZl`
- **Remote:** `http://local_proxy@127.0.0.1:18040/git/adamandao177-stack/labsearch`

### Commit conventions

Write clear, descriptive commit messages in the imperative mood:

```
Add search endpoint for lab experiment records
Fix query parsing for numeric range filters
Update README with installation instructions
```

When pushing, always set the upstream branch:

```bash
git push -u origin <branch-name>
```

## Development Guidelines

Since this project has no code yet, the following are recommended starting conventions to adopt as implementation begins:

### If the project is Python

- Use a virtual environment (`venv` or `conda`)
- Declare dependencies in `pyproject.toml` or `requirements.txt`
- Follow PEP 8 style; use a linter such as `ruff` or `flake8`
- Place source code under `src/labsearch/` or a top-level `labsearch/` package
- Place tests under `tests/` using `pytest`

### If the project is JavaScript/TypeScript

- Use `npm` or `pnpm` for package management
- Follow ESLint and Prettier conventions
- Place source under `src/`
- Place tests under `src/__tests__/` or a top-level `tests/`

### General conventions to follow

- Do not commit secrets, credentials, or large binary data files
- Add a `.gitignore` early in development appropriate to the language/framework
- Keep functions small and focused on a single responsibility
- Write tests alongside new functionality, not as an afterthought

## Tasks for AI Assistants

When working in this repository:

1. **Before making changes:** Review this file and the README to understand current project scope.
2. **When adding first code:** Set up the project structure (language config, package manager, `.gitignore`) before implementing features.
3. **When updating the project:** Keep this `CLAUDE.md` current — update the directory tree, development commands, and conventions as they evolve.
4. **Do not invent requirements:** The project is early-stage; only implement what is explicitly requested.

## Updating This File

Update this file whenever:
- Source files are added and the directory structure changes
- A build, test, or lint command is established
- New conventions or patterns are introduced
- Dependencies are added with significant impact on how the project is structured
