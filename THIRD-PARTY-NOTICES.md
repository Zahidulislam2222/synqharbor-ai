# Third-party notices

Project source is Apache 2.0; dependencies retain their own licenses. Installed
package metadata and license files are authoritative.

| Component | License family |
|---|---|
| Next.js, React, Motion, Lenis | MIT |
| TypeScript | Apache-2.0 |
| Lucide icons | ISC |
| Manrope and Instrument Serif fonts | SIL Open Font License 1.1 |
| Installed Fontsource Manrope and Instrument Serif packages | OFL-1.1 |

Original harbor artwork was generated for this project; the silent loop was made
locally using FFmpeg. No purchased template, customer logo or testimonial is included.
Design guidance informed choices without redistributing its source/assets.
Retain required notices and review licenses after dependency changes.

## Backend and model components

FastAPI, SQLAlchemy, Uvicorn, Pydantic, Alembic and HTTPX retain their installed package licenses. psycopg and psycopg-binary are LGPL-3.0-only and are used unmodified as installed libraries. cryptography (two-step sign-in secret encryption) is Apache-2.0 or BSD-3-Clause. segno (two-step setup QR code) is BSD-3-Clause. The build-time image optimizer sharp bundles libvips under LGPL-3.0; it runs during the build and is not part of the published static site. PostgreSQL uses the PostgreSQL License; gVisor uses Apache-2.0; Ollama uses MIT. Qwen3 and Qwen2.5-Coder model weights retain the licenses published with their exact selected model artifacts. Verify the applicable model card/license and keep its notices when redistributing weights. Runtime binaries and model weights are installed separately from this source repository.
