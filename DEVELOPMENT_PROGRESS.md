# Development progress

| Phase | Status |
| --- | --- |
| 1 Planning and architecture | Done |
| 2 Frontend | Done |
| 3 Backend | Done |
| 4 Database | Done |
| 5 Machine learning | Done |
| 6 Security and performance | Done |
| 7 Testing | Done |
| 8 Docker | Done. Online deployment: **not done**, needs your hosting account |
| 9 Documentation | Done. Publishing: `docs/GITHUB.md` |
| 10 Resume and interview | Done |

## Last test run

| Tests | Result |
| --- | --- |
| Backend (Pytest, MySQL 8.4) | 52 passed |
| Frontend (Vitest) | 20 passed |
| Browser (Playwright, against the Docker container) | 7 passed |
| Docker image | builds, container is healthy, migrations and seed work |

## Version 2: weak points and what was done

| Weak point | Change | Result |
| --- | --- | --- |
| The distance was only an estimate | Four points on the floor give real metres (homography), map from above | in simulation: error 2.26 m to 0.61 m, dangers found 51% to 92%, false alarms 6% to 13% |
| The helmet network was tested only with 154 photos | Training and test with surveillance pictures | 2,644 people from surveillance cameras: false alarms 18% to 8%, missing helmets found 97% to 97%; photos of building sites: found 82% to 94%, false alarms 2% to 1%. Vests a little worse: found 93% to 91%, false alarms 8% to 10% |
| Single wrong pictures could start an alarm | Vote over one second for each person | tests with single wrong answers |
| A browser had to be open | The server watches network cameras (RTSP) alone and connects again | test with a real RTSP stream from a camera program |
| Fast forklifts were not noticed | Speed in km/h from the floor | tests with known speeds |
| Only a website for a laptop | Layouts for phone, tablet and large screens, installable app, HTTPS in the home network with QR code (needed for the camera) | every page tested in five sizes |

## Known limits

- No password reset by email (needs a mail provider).
- Single pictures get a wrong answer now and then (10% of the people with a vest in the test), also in the example video. Votes and 1.5 seconds remove most of them.
- Metres need a flat floor and four points that somebody measured. If the camera is moved, the points must be set again.
- The example video is made of single photos, so the speed of its forklifts is not real.
- The address of a network camera can contain a password. It is saved in the database and never shown again, but it is not encrypted.
- People who are hidden behind a machine are not seen.
- A cap, a white hat or an orange shirt can be mistaken for a helmet or a vest.
- The network cameras were tested with a camera program, not with a real camera in a hall.
- It is not a certified safety system and does not replace barriers or training.
- Running checks are in memory: a restart of the server ends them. Network cameras start again.
- The GitHub Actions workflow had not run on GitHub yet when this was written. The linter, the tests and the Docker build were run by hand.

## Next step

Publish to GitHub and deploy (see `docs/GITHUB.md` and `docs/DEPLOYMENT.md`).
