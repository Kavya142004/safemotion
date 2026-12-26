# SafeMotion: Workplace Risk Detection using Computer Vision

SafeMotion watches the camera of a workplace. It tells the safety officer when somebody works without a helmet or a
vest, walks next to a moving forklift, or stands in a forbidden zone. Videos are never saved, and faces in saved pictures are hidden.

![Watching the loading dock with a map of the floor](docs/screenshots/watch.png)

| Start page | Dashboard | An incident |
| --- | --- | --- |
| ![Start page](docs/screenshots/start.png) | ![Dashboard](docs/screenshots/dashboard.png) | ![An incident](docs/screenshots/incident.png) |

## Features

- **Live camera, video or photo:** the browser sends one picture after the other, so a video is never uploaded or saved.
- **Network cameras (RTSP):** the server watches them alone, day and night, also when no browser is open.
- **Helmet and vest:** checked for each person alone. People who are too far away are counted, but not judged.
- **Real metres:** click the four corners of a rectangle on the floor once. Then distances are measured on the floor, and a small map shows everybody from above. Without that, the height of the person gives an estimate.
- **Forklifts:** warning when a person is too near to a moving one, or when one drives too fast. Drivers and parked forklifts do not count.
- **No-entry zones:** drawn on the picture of the camera with clicks or the keyboard.
- **Rules for each camera:** an office door does not need a helmet, a building site does.
- **One message, not hundreds:** the last second of each person is a vote of many pictures, a risk has to last 1.5 seconds, and it is reported once a minute. A sound can warn at once.
- **Incident workflow:** a supervisor writes what was done, only a safety officer closes the incident. CSV report.
- **Where and when:** incidents as points on the camera picture, by kind and by hour.
- **Privacy:** faces are hidden before a picture is saved, and nobody is recognized by name.
- Roles for supervisors, officers and administrators, audit log, notifications, dark theme, layouts for phone, tablet, laptop and large screens. Installable as an app, with HTTPS in the home network and a QR code (needed for the camera of a phone).

## Machine learning results

Three networks work together:

1. **People:** YOLOX-tiny by Megvii, a ready network trained on COCO. I did not train it.
2. **Helmet and vest:** my own classifier looks at each person alone. MobileNetV2 with a new head (2,405,698 weights),
   trained with 11,465 people: photos of building sites (Construction Safety) and pictures of real surveillance cameras (CUMT-HelmeT).
3. **Forklifts:** my own detector in the style of CenterNet (2,629,861 weights), trained with 1,862 pictures.
   One map says where the middle of a forklift is, other maps say how large it is.

**Test with pictures that are not in the training**

| Risk | Test people | Found | False alarms | ROC AUC |
| --- | --- | --- | --- | --- |
| No helmet, photos of building sites | 154 (17 without) | **94%** | 1% | 0.950 |
| No helmet, surveillance cameras | 2,644 (709 without) | **97%** | 8% | 0.987 |
| No vest, photos of building sites | 161 (56 without) | **91%** | 10% | 0.938 |

Version 1 was trained without surveillance pictures. On the 2,644 people from surveillance cameras it found 97% of the missing helmets, but with 18% false alarms.
Vests became a little worse: version 1 found 93% of the missing vests with 8% false alarms. The new pictures have no labels for vests.

| Forklifts | Result |
| --- | --- |
| Test pictures | 287 with 269 forklifts |
| Found | **91%** |
| Boxes that are really a forklift | 89% |
| Average precision (50% overlap) | 0.932 |

**How exact are the metres?** Pictures have no distance written on them, so I simulated 40 cameras and 6,000 situations with small errors in
boxes and clicks (`ml/test_distance.py`). The rule warns below 3 metres:

| Method | Mean error | Dangers found | False alarms |
| --- | --- | --- | --- |
| Height of the person (version 1) | 2.26 m | 51% | 6% |
| Four points on the floor (version 2) | **0.61 m** | **92%** | 13% |

More false alarms are the price: a careful warning a bit too early is better than none. This is a simulation, not a real hall.

Many forklift pictures come from the same videos. Pictures that look alike get the same group number, and a group is
completely in the training or completely in the test. All limits were chosen with validation pictures.

**Limits:** the test photos of building sites are few, and there are no surveillance pictures with labels for vests. The rules over time
(votes of one second, 1.5 seconds of risk) remove single wrong answers in a video.

## Technology

| Part | Used |
| --- | --- |
| Frontend | React 19, TypeScript, Tailwind CSS, TanStack Query, Vite |
| Backend | Python 3.13, Flask, SQLAlchemy 2, Alembic, Pydantic |
| Database | MySQL 8.4 |
| Machine learning | TensorFlow and Keras (training), ONNX Runtime (prediction), YOLOX-tiny, OpenCV, NumPy, Pandas |
| Video | The browser reads the camera or file and sends JPEG pictures. OpenCV with FFmpeg reads network cameras (RTSP, HTTP). MediaMTX plays a network camera for tests |
| Testing | Pytest with a real MySQL, Vitest, Playwright |
| Delivery | Docker, Docker Compose, GitHub Actions |

## Architecture

```mermaid
flowchart LR
  B[React: camera, video, photo] -->|up to 4 pictures per second| A[Flask routes]
  N[Network camera] -->|RTSP| W[One thread per camera] --> A
  A --> P[YOLOX: people]
  P --> G[Own network: helmet, vest]
  A --> F[Own detector: forklifts]
  G --> M[Monitor: same person, votes, speed]
  F --> M
  M --> R[Rules of the camera, metres on the floor]
  R -->|new incident, faces hidden| D[(MySQL)]
  T[ml/ training scripts] -->|ONNX files| G
```

A running check lives in the memory of the server: the numbers of the people and how long each risk lasts. The
database gets a row only for the check itself and for each incident. The application is one process with threads, so a
dictionary with locks is enough. A network camera has its own thread that connects again when the camera was away.

## Database

```mermaid
erDiagram
  CAMERAS ||--o{ CHECKS : "is watched in"
  USERS ||--o{ CHECKS : starts
  CAMERAS ||--o{ INCIDENTS : has
  CHECKS |o--o{ INCIDENTS : finds
  USERS ||--o{ NOTIFICATIONS : receives
  USERS ||--o{ REFRESH_TOKENS : has
  USERS ||--o{ AUDIT_LOGS : causes
```

## Run it

### With Docker (easiest)

```bash
cp .env.example .env
```

Fill in `JWT_SECRET`, `MYSQL_PASSWORD` and `DEMO_PASSWORD` in `.env`, then:

```bash
docker compose up --build -d
```

```bash
docker compose exec app python -m app.cli seed
```

Open http://localhost:8000. Demo accounts: `supervisor@example.com` and `officer@example.com` and `admin@example.com`.

### On a phone, tablet or another computer

1. Connect both devices to the same Wi-Fi and open **Settings** in the app.
2. Type the IP address of the computer (Windows: `ipconfig`, Linux: `hostname -I`) and scan the QR code with the phone.
3. The phone opens `https://<IP address>:8409`. The first time it warns about the certificate, because the
   computer made it itself: choose "Advanced" and continue.

The layout changes with the screen: a bar at the bottom on phones, a menu button on tablets, a fixed menu on laptops.
"Add to Home Screen" puts the app on the phone. A real installation with an offline copy needs a trusted certificate,
so it works on `localhost` and after a deployment. A browser test opens every page in five sizes, from 360 to 1920 pixels.
If the phone finds no page, allow port 8409 in the firewall of the computer.

### Without Docker

You need Python 3.13, Node 22 and MySQL 8. Create a database called `safemotion` and set
`DATABASE_URL` and `JWT_SECRET` in `.env`.

```bash
cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
```

```bash
alembic upgrade head && python -m app.cli seed && flask --app app.main run --port 8000 --debug
```

In a second terminal:

```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:5173.

### Environment variables

| Name | Needed | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | yes | MySQL address |
| `JWT_SECRET` | yes | At least 32 random characters |
| `ENVIRONMENT` | no | `production` turns on secure cookies (needs HTTPS) |
| `DEMO_PASSWORD` | no | Password for the demo accounts |
| `WATCH_CAMERAS` | no | `false`: the server does not open network cameras |

## Tests

```bash
cd backend && pytest
```

```bash
cd frontend && npm test
```

```bash
cd frontend && BASE_URL=http://localhost:8000 DEMO_PASSWORD=your-demo-password npm run e2e
```

`pytest` needs a MySQL server at `root:mysql@127.0.0.1:3306` (or set
`TEST_DATABASE_URL`). See [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md) for the last results.

## API

Main routes (all start with `/api/v1`):

| Method and path | What |
| --- | --- |
| `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Sessions |
| `GET, POST /cameras` | List or add a camera (add: officer) |
| `GET, PUT, DELETE /cameras/{id}` | Rules and zones (change: officer) |
| `GET, PUT /cameras/{id}/picture` | Background for the zones |
| `GET /cameras/{id}/live` | What the server sees in a network camera now |
| `POST /checks` | Start watching: live, video or photo |
| `POST /checks/{id}/frames?seconds=` | One picture (JPEG in the body), returns people, forklifts, risks |
| `POST /checks/{id}/stop` | End and save the totals |
| `GET /incidents?status=&kind=&camera_id=` | Incidents, newest first |
| `GET /incidents/{id}`, `GET /incidents/{id}/picture` | One incident |
| `PUT /incidents/{id}/action` | Write what was done |
| `POST /incidents/{id}/close` | Close (officer) |
| `GET /incidents/report.csv` | Report (officer) |
| `GET /dashboard`, `GET /model-card` | Totals and test results |
| `/admin/users`, `/admin/audit` | Administration |

## Train the model again

The trained models are in `backend/app/ml/artifacts`. To train again, install `tensorflow`, `tf2onnx`, `scikit-learn`
and `pandas`, download the three data sets (addresses in `ml/prepare_data.py`), and run in `backend/`:

```bash
python -m ml.prepare_data <forklift folder> <construction site folder> <surveillance folder>
```

```bash
python -m ml.train_forklifts
```

```bash
python -m ml.train_gear
```

`python -m ml.prepare_demo <forklift folder> <photo folder>` makes the example video and the demo incidents.
`python -m ml.test_distance` repeats the test of the metres.

## Deploy and publish

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/GITHUB.md](docs/GITHUB.md). More about the
decisions is in [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md).

## License

MIT for the code. YOLOX-tiny: Megvii, Apache 2.0. Forklift pictures (training, example video, demo): Forklift Person Dataset by
Nhathuyy, Apache 2.0. Helmets and vests (training only): Construction Safety, Roboflow 100, CC BY 4.0, and CUMT-HelmeT
(github.com/wwwwww365/CUMT-HelmeT), "only for study and research": none of its pictures are in this repository, and before you sell something with
this network you have to ask the authors or train without them. Demo photos of building
sites, CC BY 2.0, faces blurred and boxes added: "Damage assessment in Saipan" by Western Area Power
(flickr.com/photos/westernareapower/20743525830) and "VU0K0498.jpg" by Christopher Michel (flickr.com/photos/cmichel67/39945175).
MobileNetV2 start weights: Google, Apache 2.0.
