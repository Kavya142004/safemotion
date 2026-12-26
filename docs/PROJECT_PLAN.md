# Project plan

**Problem.** Safety rules exist, but nobody can watch every corner all day. Most risks are seen only after an accident, and paper reports do not show where and when they happen.

**Solution.** The cameras that are already there become a second pair of eyes. The app reports only risks that last, shows where they happen again and again, and follows each one until it is solved.

**Users.** Supervisors who watch a place and write what was done, safety officers who make the rules and close incidents, and an administrator who manages accounts.

## Functional requirements

1. Find people without helmet or vest in a camera, video or photo.
2. Warn when a person is too near to a moving forklift or in a forbidden zone.
3. Different rules for each camera.
4. Follow every incident until an officer closes it.

## Non-functional requirements

- Several pictures per second on a normal CPU.
- No video and no visible face is saved.
- One wrong answer of a network does not make an incident.
- Tests of the rules do not need the networks.
- Security: Argon2 password hashes, short access tokens, rotating refresh cookies, rate limits, audit log. Data of other users answers 404.

## Three small networks instead of one

There is no free data set with people, helmets, vests and forklifts together. Finding people is a solved problem, so I took a
ready network. For the two other questions I trained my own. Each part can be tested and replaced alone.

## A classifier for each person

A detector for helmets finds helmets, also on a table. The question is if *this person* wears one. So the app cuts out each
person and asks the network. The position in the picture is kept (no average pooling), because a helmet belongs on the head.

## A detector without anchor boxes

The forklift network draws a map of 40 x 40 places with a hill in the middle of each forklift. The highest points are the
answers. This idea is from CenterNet, and it is much less code than YOLO.

## Metres on the floor

A camera does not know metres. But the floor is flat, and four points of a known rectangle are enough to calculate a homography: a 3 x 3 matrix that turns a
place in the picture into a place on the floor. Feet and wheels stand on the floor, so their places are exact. A forklift is a box, and the corner that is nearest to the
person counts. Without the four points the app falls back to version 1: a person is about 1.7 m high, and that gives the scale.

## Memory over time

Each person keeps a number from picture to picture (nearest box). The answers for helmet and vest of the last second are averaged, and a risk of
the same number has to last 1.5 seconds.
This is simple code, and it removes most false alarms of single pictures.

## The browser reads the video

Uploading a video of one gigabyte only to look at it is slow, and it would have to be deleted again. The browser plays the
video and sends small pictures, exactly like the live camera. So there is only one way through the code.

## Threads for network cameras

A browser cannot open RTSP, and nobody wants to keep a browser open at night. So the server reads these cameras itself, one thread for each. It takes the newest
picture and skips the ones it is too slow for. For many cameras I would move this into an own program with a queue.

## Folder structure

```
backend/
  app/api/        Flask routes: cameras.py, checks.py, incidents.py
  app/ml/         people.py, gear.py, forklifts.py (one network each), scene.py puts them together
  app/services/   rules.py (what is a risk), floor.py (metres), monitor.py (memory over time), live.py (running checks), streams.py (network cameras)
  app/data/       demo cameras and incidents
  ml/             preparation, training, demo
  app/api/        routes: check input and owner, call services
  app/db/         tables and database session
  app/core/       settings, security, errors, cache, logging
  alembic/        database migrations
  tests/
frontend/src/     pages, components, lib, test
frontend/e2e/     browser test
```
