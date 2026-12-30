# Front end

The web app goes here. The app itself isn't started yet. These folders are ready for it.

| Folder | What goes in |
|---|---|
| `samples/screens` | **Hans's samples:** one file or folder for each screen |
| `samples/assets` | Logos, icons, images and fonts that the samples use |
| `public` | Files the app serves as they are, such as the favicon |
| `src/api` | Requests to the backend, and the shared types |
| `src/pages` | One file for each screen |
| `src/components` | Parts used on several screens, such as buttons and tables |
| `src/styles` | Colours, fonts and shared styles |

## Upload the samples

1. On GitHub, open `frontend/samples/screens`.
2. Click **Add file**, then **Upload files**, and drag the files in.
3. Click **Commit changes**.

Start each name with its screen number, so the files stay in order:

| Name | Screen |
|---|---|
| `0-login` | Sign in, with a password or Google |
| `0-create-account` | Create an account |
| `0-forgot-password` | Forgot password, and choose a new one |
| `1-my-cases` | My cases |
| `2-new-case` | New case |
| `3-approve-plan` | Approve the plan |
| `4-progress` | Watch the research |
| `5-report` | Final report and verdict |
| `6-source` | Open a source |

"When a person must decide" and "Review and finish" aren't used any more. The backend has no requests for them.

**Never upload** keys, `.env` files or client documents.

## Build it

- **What each screen calls:** [technical specification, section 4](../TECH_SPEC.md#4-requests-between-frontend-and-backend)
- **Order of work:** [build plan](../BUILD_PLAN.md)
- **Run the backend:** [backend README](../backend/README.md)

The `.gitkeep` files only keep empty folders on GitHub. Delete one once its folder has a real file.
