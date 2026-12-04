# CVS module and study flow plan

- [x] Verify the Codespace restore and push the baseline as `e8d514f`.
- [x] Verify MED203 with targeted Firestore reads. Publish the supplied L1–L83 schedule, 24 practical sessions, and 11 reviewed resources across eight subjects in one batch.
- [x] Add subject → teacher → videos and materials navigation. Faculty recordings stay in the assigned lesson’s department workspace.
- [x] Measure the baseline transfer and move catalogue loading, media previews, and PDF code to explicit requests. Route supported hosted attachments directly from R2.
- [x] Test desktop and mobile navigation, saved progress, shared items, Back, faculty folders, links-only groups, and the legacy Anatomy URL. Inspect screenshots and refine the subject tiles and teacher workspace.
- [x] Verify the release with Astro static validation, the production build, 262 automated tests, and Playwright interactions on the local Vercel output.

The lecture numbers and scheduled lecturers come from the supplied 2026 syllabus. Public supplemental references retain their actual author or publisher. The ASU Cardiology Department’s public chest pain and dyspnea recordings are supplementary faculty material. The authenticated 2026 ASU2Learn resource links are pending course access. [ASU2Learn course directory](https://asu2learn.asu.edu.eg/medicine/course/index.php?categoryid=119) · [ASU Cardiology Department](https://www.youtube.com/channel/UC_dAs0qvUarMi5rvhjcVCQg)

The baseline CDN returned 143,207 transferred bytes for the 885,210-byte, 941-record materials response. This is the catalogue payload removed from cold study navigation. Firestore’s free outbound allowance is 10 GiB per month and Vercel Hobby includes 100 GB of Fast Data Transfer. R2 Standard has free Internet egress with separate storage and operation allowances. The provider dashboards show actual usage across traffic. [Firestore pricing](https://firebase.google.com/docs/firestore/pricing) · [Vercel CDN usage](https://vercel.com/docs/manage-cdn-usage) · [R2 pricing](https://developers.cloudflare.com/r2/pricing/)

The final desktop and mobile runs made zero catalogue API requests during the tested study flow. The 320 px teacher list and 390 px module grid passed the horizontal-overflow checks. The first video was requested only after selection or when opening a shared item URL. The attachment tests cover both the direct storage path and the server fallback.
