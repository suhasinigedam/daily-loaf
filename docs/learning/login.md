This feature has plenty in it:

What I built: login end to end. Angular form, AuthService, interceptor, a FastAPI login endpoint, the users table, Argon2 hashing, JWT, a create-user command, and tests on both sides.
What I learned:
SQL basics;
hashing (one-way) vs storing passwords;
JWTs (readable by anyone, but only the server can sign them);
subscribe, switchMap, interceptors;
HttpTestingController;
the same error for a wrong email or a wrong password.
What was hard:
the real secret got into .env.example, and gitleaks caught it;
rotating the secret and cleaning the commit history;
editor vs terminal editing the same file;
ports already in use;
a test caught the leftover dev login.
Interview line: "Automated secret scanning caught a key I'd accidentally put in a template file; I rotated it, squashed it out of the PR history, and documented the .env vs .env.example rule."