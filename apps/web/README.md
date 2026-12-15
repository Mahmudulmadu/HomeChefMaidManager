# HomeChef AI — web app

Next.js (static export) + Tailwind CSS. The pages are Home, Chat, Kitchen, Staff, Budget, Settings and Sathi (the helper's page).

The API serves the built pages (`npm run build` writes them to `out/`). To run everything together, use the commands in the [main README](../../README.md). While developing, `bash scripts/dev.sh` from the project root starts the web app on :3000 with hot reload, next to the API on :8000.

```bash
npm install
npm run build   # type-check and static export
npm run lint
```
