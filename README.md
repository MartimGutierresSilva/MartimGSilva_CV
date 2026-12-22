# Martim Gutierres Silva: 3D CV website

A CV with two versions on one page. The first screen shows both side by side, and a switch at the top moves between them.

- **Professional** (`#professional`): a plain CV with a photo, logos and text.
- **Interactive** (`#interactive`): scrolling moves a camera around a 3D head. Each sticker on the head is a stop in the timeline, followed by research projects, publications, awards and skills.

Add `#professional` or `#interactive` to the site's address to link straight to one version.

The head is a stylised 3D portrait of Martim, built with Blender scripts. See [character/README.md](character/README.md).

It is a static site: no server, no database, no paid services.

## See it on your computer

Double-click `preview.cmd`. It opens the built site (`web/dist`) in your browser. Close the black window to stop it.

It only needs Node.js. On Mac or Linux, run `node serve.mjs`.

## Change the content

Both versions read the same files, so a change shows up in both.

| What | File |
| --- | --- |
| Name, intro, photo, small print in the corners, contact links | `web/src/data/profile.ts` |
| Timeline (education and jobs) and teaching | `web/src/data/resume.ts` |
| Research, publications, awards, skills | `web/src/data/works.ts` |
| Detail page of a research project | `web/src/content/works/<slug>.md` |
| Logos and the photo (`martim.jpg`) | `web/public/images/` |
| Text on the first screen | `web/src/ui/Chooser.tsx` |
| Card pictures | `web/public/works/covers/` |
| Page title and search description | `web/index.html` |
| 3D head, stickers and camera path | [character/README.md](character/README.md) |

To add a link to a paper, give its row in `works.ts` a `link`. To give a row a detail page, add a `slug` and a markdown file with the same name.

The timeline has six entries because the 3D file has six camera stops. Adding a seventh means rebuilding the 3D file too.

To see changes as you type:

```bash
cd web
npm ci          # first time only
npm run dev     # http://localhost:5173
```

Run `npm run build` to refresh `web/dist`, which is what `preview.cmd` shows. If `npm` gives an error, reinstall Node.js from [nodejs.org](https://nodejs.org).

## Put it online for free (GitHub Pages)

GitHub builds the site for you, so this works even if `npm` doesn't run on your computer.

1. Create a free account at [github.com](https://github.com).
2. Create a new **public** repository, without a README. Name it `YOUR-USERNAME.github.io` for the address `https://YOUR-USERNAME.github.io/`. Any other name, such as `cv`, gives `https://YOUR-USERNAME.github.io/cv/`.
3. In this folder, open a terminal and run the commands below. Git may ask you to sign in through the browser.

   ```bash
   git init -b main
   git add .
   git commit -m "My CV website"
   git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
   git push -u origin main
   ```

4. On GitHub, open your **repository** (not your profile), then its own **Settings** tab, in the row with Code, Issues and Pull requests. Choose **Pages** on the left and set **Source** to **GitHub Actions**. (If you only see "Add a domain", you are in your account settings.)
5. Open the **Actions** tab, choose **Deploy to GitHub Pages** and click **Run workflow**. (The run from step 3 fails if Pages wasn't switched on yet. That is fine.)

After a minute or two the site is live. From then on, every push to `main` updates it.

**Before you push:** the repository is public, and so is everything in it.

- PDF files are ignored on purpose, because the CV has a phone number on it. The site doesn't show the number either.
- Git stores your email address in every commit. To keep it private, turn on "Keep my email addresses private" in GitHub's email settings and use the `noreply` address shown there: `git config user.email "..."`.

## Licences

- **Code:** MIT, © 2026 Sen Zheng, from [sen-3d-resume](https://github.com/dayinji/sen-3d-resume). Keep `LICENSE` and the credit in the footer.
- **Everything else** (CV content, logos, fonts, 3D head, lighting): see [NOTICE](NOTICE).
