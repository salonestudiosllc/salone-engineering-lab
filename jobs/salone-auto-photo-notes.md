# Brief: SALONE AUTOMOTIVE — repair photo log (v0)

Independent Porsche and BMW shops photograph repair jobs on their phones, but the photos end up
scattered in camera rolls and text threads. Build the core library for a job photo log:

- Create a repair job (VIN, year, make, model, mileage, customer complaint).
- Attach photo records to a job: file name, when it was taken, a stage (before / during / after),
  and a short technician note. Do not store image bytes yet — just the records.
- List a job's photos in time order, grouped by stage.
- Export a job as a simple HTML page the shop could show a customer: vehicle, complaint, and
  each stage with its notes. Escape all user text so the page is safe.
- Save and load all jobs from a single JSON file.

Keep it tiny: this is the engine a later Android app (Kotlin + Jetpack Compose) and web page will use.
No AI explanations yet, no accounts, no cloud storage.
