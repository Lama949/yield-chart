# 30-year yields with daily updates

1. Create a free account at github.com, then a new **public** repository.
2. Choose "uploading an existing file" and drag in `index.html`, `update.py` and `README.md`.
3. Choose Add file > Create new file, name it `.github/workflows/update.yml`, paste in the contents of that file from the zip, and commit.
4. In Settings > Actions > General > Workflow permissions, select "Read and write permissions".
5. In Actions > Update yields, choose "Run workflow". The log shows each country's latest date or FAILED.
6. In Settings > Pages, choose "Deploy from a branch", `main`, `/ (root)`. Your page address appears there.

It then runs each weekday at 23:17 UTC. Sources publish with a delay, so the newest value can be a day or more old.

Automatic: US, Germany, Canada, Japan.
Manual (edit table or CSV import): UK, Australia, France, Italy, Spain, Switzerland.
Edits made on the page are stored only in your browser.
