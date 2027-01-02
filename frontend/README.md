# Front end

The Fine Print web app: Next.js 16, React 19 and TypeScript. It follows the [approved design](https://claude.ai/artifact/3YJZi3de6hrXdDRKWGaiw3).

## Run it

**Quick way:** `./run_app.sh` in the main folder starts the backend and the finished app together. The steps below are for working on it.

1. **Start the backend first.** See the [backend README](../backend/README.md). It runs on `http://localhost:8000`.
2. In this folder, run `npm install` once, then `npm run dev`.
3. Open <http://localhost:5173>.

Use `localhost`, not `127.0.0.1`. The backend accepts one address, `FRONTEND_ORIGIN` in `backend/.env`, and the default is `http://localhost:5173`.

If the backend runs somewhere else, copy `.env.example` to `.env.local` and change `NEXT_PUBLIC_API_URL`.

| Command | What it does |
|---|---|
| `npm run dev` | Runs the app while you work on it |
| `npm run build`, then `npm start` | Runs the finished app. It is faster, so use it for the demo |
| `npm run check` | Checks types and style |
| `npm test` | Tests the logic, such as the progress bar and number formats |
| `npm run types` | Makes `src/api/schema.d.ts` again from the running backend. Do this after a response format changes |

## Screens

| Address | Screen | Files in `src/screens` |
|---|---|---|
| `/login`, `/reset-password` | Sign in, create an account, forgot password, new password | `Login`, `ResetPassword` |
| `/` | My cases | `Cases` |
| `/cases/new` | New case | `NewCase` |
| `/cases/[id]/plan` | Making the plan, approve the plan, not a Hong Kong company | `Plan`, `MakingPlan`, `NotHongKong` |
| `/cases/[id]/research` | Watch the research, stopped, something went wrong | `Research`, `Ended` |
| `/cases/[id]/report` | Report and chat | `report/`, `chat/` |
| `/cases/[id]/report/edit` | View and edit the report | `editor/` |
| `/cases/[id]/source/[pageId]` | One source page and how a figure was worked out | `Source` |

## Folders

| Folder | What is in it |
|---|---|
| `src/app` | One small file for each address |
| `src/screens` | The screens |
| `src/components` | Parts used on several screens, such as the top bar and icons |
| `src/api` | All requests to the backend, and its formats. Screens never call `fetch` themselves |
| `src/lib` | Logic without any screen, with tests |
| `src/styles` | `globals.css` is shared. Each other file belongs to one screen |
| `public/ducks` | The duck animations |

## Good to know

- **The login is a cookie that scripts can't read,** so the app never holds a password or a token.
- **The progress bar is an estimate.** Each step fills slowly and jumps to 100% when the backend says it is done.
- **Each screen has its own skeleton** in `src/screens/skeletons`, made of the real screen's classes and the pieces in `src/components/Skeleton.tsx`. If you change a layout, change its skeleton too.
- **The microphone uses the browser's own speech service.** In Chrome, Google handles the sound. To use another service, such as Wispr Flow, add it in `src/lib/speech.ts`.
- **An edited report is a separate copy.** The agents' report never changes, and the copy says that its changes weren't checked.
- **Chat answers** follow [CHATBOT_RESPONSE_GUIDE.md](../CHATBOT_RESPONSE_GUIDE.md).
- **Google sign-in** works once `GOOGLE_CLIENT_ID` is in `backend/.env`.

**Never upload** keys, `.env` files or client documents.
