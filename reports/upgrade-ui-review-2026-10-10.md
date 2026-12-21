# UP-06 diagnostic and outcome UI review

2026-10-10. Exact accepted app `0e1eab7969e8`, fingerprint `f542a42e754d3d9148008ac47ee9fd70ac8dac3b8e3089cdb2890d1d61bb07f3`.

`scripts/render_upgrade_ui.py` executes the real dashboard/knowledge renderers in the accepted image on network none, using invented unavailable-crawler/provider/abstention/conflict data. Actual accepted CSS is embedded for offline browser inspection. No live records, tokens or providers are used. Existing `answer_outcomes_test.py` supplies separate real authenticated HTTP/CSRF/pause/retry acceptance.

Chrome inspection at 390x844 mobile and 1280x900 desktop measured document width equal to viewport width on both pages. Screenshots were visually inspected inline. Saved screenshot requests were refused by the Chrome plugin's configured filesystem roots, so no screenshot files are claimed. The dashboard shows “Unavailable” and “Check capture/background services”; the services summary explicitly counts web/database/worker/scheduler. On mobile the existing table region scrolls internally; broad table accessibility is not certified.

Outcome page visibly separates insufficient evidence, provider error and publication conflict. Only provider error offers a retry. Two error regions have role=alert. The skip link receives visible focus and activates #main. From the Question control, actual Tab events reach Scope, Project, Ask AI, Preview evidence locally and Retry provider request, each with a solid focus outline.

Scope: static renderer/CSS layout and keyboard inspection plus separate isolated HTTP tests. No form was submitted in the static browser fixture. This does not certify native Safari, companion desktop/plugin interactions, all accessibility criteria or an end-to-end signed-in browser workflow.
