## Project Setup

```sh
npm install
```

Copy the example environment file and set your Google OAuth web client ID:

```sh
cp .env.example .env
```

- `VITE_API_BASE_URL` — backend API base URL.
- `VITE_GOOGLE_CLIENT_ID` — Google OAuth 2.0 web client ID used by Google Identity Services.

### Compile and Hot-Reload for Development

```sh
npm run dev
```

### Type-Check, Compile and Minify for Production

```sh
npm run build
```

### Linting and formatting

```sh
npm run check
```

```sh
npm run fix
```
