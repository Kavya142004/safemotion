# Resume and interview preparation

Read the code before you use this. If you cannot explain a line below in your own words, look at
the file that is named next to it.

## Resume entry

**SafeMotion: Workplace Risk Detection using Computer Vision** | Python, Flask, React, TypeScript, MySQL, TensorFlow/Keras, OpenCV, RTSP, YOLOX, ONNX, Docker

- Developed a real-time workplace safety monitor with three neural networks (people, helmet and vest, forklifts) that runs on a CPU and finds 97% of missing helmets on unseen surveillance pictures (8% false alarms) and 91% of missing vests.
- Built and trained an anchor-free forklift detector in Keras (average precision 0.93) and a rule engine with tracking, floor calibration by homography, forklift speed and no-entry zones; dangerous distances found in simulation rose from 51% to 92%.
- Created a Flask, React and MySQL web app with live camera, RTSP network cameras, zone editor, incident workflow, role-based access and automatic hiding of faces, covered by 79 automated tests.

## 60-second explanation

"SafeMotion watches a workplace camera and finds risks before an accident happens. The browser sends pictures from a camera
or a video. One network finds people, my own network checks if each person wears a helmet and a vest, and my own detector finds
forklifts. Then rules decide what is a risk: missing gear, too near to a moving forklift, a forklift that is too fast, or a forbidden zone. Distances are real metres, because four points on the floor are
measured once. A risk has to
last 1.5 seconds with the same person, so the officer does not get hundreds of messages. On unseen pictures of surveillance
cameras it finds 97% of missing helmets. Videos are never saved, and faces are hidden before a picture is stored. What I am careful
about: the floor must be flat, and it helps a safety officer but does not replace barriers."

## Architecture in short

A picture goes to `checks.py`. `scene.py` asks the three networks, `rules.py` finds the risks, and `monitor.py` decides which
of them are new incidents. Officers work with `incidents.py` and `cameras.py`.

## 20 questions and answers

1. **Which parts of the AI are yours?** The helmet and vest classifier and the forklift detector: data preparation, training and test. The network for people is a ready YOLOX-tiny.
2. **Why not one YOLO for everything?** No free data set has all labels. If a picture has forklifts without a label, YOLO learns that they are background.
3. **How does your detector work?** For each of 40 x 40 places it says how likely the middle of a forklift is there, plus width, height and the exact position. The local maxima are the answers.
4. **What is the focal loss?** Almost all places have no forklift. The loss gives little weight to easy places, so the few important ones are learned.
5. **What is average precision?** The area under the precision-recall curve. An answer counts as right when it overlaps the real box by at least 50%.
6. **What is non-maximum suppression?** When several boxes lie on the same object, only the one with the highest score stays.
7. **How do you know that it is the same person in the next picture?** The box whose middle moved least gets the same number. More than 1.5 widths away is another person.
8. **How do you measure metres?** Somebody clicks the four corners of a rectangle on the floor and types its size. From these four pairs I calculate a homography, a matrix that turns picture places into floor places. Without the points the height of a person (about 1.7 m) gives an estimate.
9. **Why does the homography only work for the floor?** It maps one flat surface to another. A head is not on the floor, so I use the feet and the lower edge of the forklift.
10. **How does the server watch a network camera?** One thread for each camera reads RTSP with OpenCV and FFmpeg, takes the newest picture and uses the same code as the browser way. After an error it waits and connects again.
11. **Why do parked forklifts not count?** Every warehouse has them. The speed is the movement of the box in its own widths per second, and only faster ones are a danger. In a single photo the speed is unknown, so they count.
12. **Why is the driver not a risk?** The box of a driver lies inside the box of the forklift, and the feet are above the wheels.
13. **What happens when two pictures arrive at the same time?** Each running check has a lock, and a picture from the past is refused.
14. **What about privacy?** Pictures stay in memory. Only the picture of an incident is saved, and all heads are made of large pixels before. There is no face recognition.
15. **How does login work?** The server checks the Argon2 hash and returns a short access token (JWT) that stays in memory, plus a refresh token in an HttpOnly cookie. JavaScript cannot read that cookie, so an XSS bug cannot steal it (`api/auth.py`).
16. **What is refresh token rotation?** Every use returns a new refresh token, and the old one ends 30 seconds later. The 30 seconds are needed because a page can be reloaded before the new cookie arrives. Without them, a fast double reload signed the user out, which I found while testing.
17. **How do you stop a user from reading data of others?** Every query filters by owner. A foreign ID gives 404, not 403, so nobody learns that it exists. There are tests for this.
18. **Why MySQL and not MongoDB?** The data has clear relations and I need foreign keys, transactions and grouped queries.
19. **Where are the rate limits stored?** In memory, in `core/cache.py`. The app runs as one process with 8 threads, so that is enough. With more processes I would move them to Redis.
20. **What does Alembic do?** It keeps schema changes as versioned files, so each database can move to the current version with `alembic upgrade head`.

## Questions about devices

- **How does the app work on different devices?** One React app with responsive Tailwind classes. Phones get a bar at the bottom, tablets a menu button, laptops a fixed menu. `frontend/e2e/devices.spec.ts` opens every page in five sizes and fails when something is too wide.
- **What makes it installable?** A manifest with name and icons, and a service worker (`frontend/public/sw.js`) that keeps the files of the app. It never saves answers of the API, because they can hold personal data.
- **Why is there a Caddy container?** Browsers give the camera, the sensors and the service worker only to HTTPS or `localhost`. Caddy makes a certificate for the home network and passes the requests to the app.

## Challenges and solutions

| Challenge | Solution |
| --- | --- |
| The estimate from the height of a person missed half of the dangerous distances | Four measured points on the floor, tested with simulated cameras |
| On surveillance pictures 18% of the people with a helmet gave an alarm | Training with surveillance pictures, both sources get the same weight, and the limit looks at both |
| No data set with everything | Three networks, each with its own data |
| Pictures of one video in training and test would make the result too good | Groups of similar pictures, a group is only in one part |
| Some people have only a label for the helmet, others only for the vest | The missing label does not count in the loss |
| Hundreds of alarms for one person | Numbers for people, votes over one second, 1.5 seconds of risk, one report per minute |
| A person at the edge of the picture had a visible face, because the head was not in the middle of the box | The whole upper part is hidden when the picture cuts a person, with an own test |
| A parked forklift beside a footpath gave alarms all day | Only moving forklifts count |

## Possible improvements

- Collect pictures of one real hall and measure again.
- Labels for vests in surveillance pictures.
- Two cameras that see the same floor from two sides.
- More risks: ladders, falls, gloves.
