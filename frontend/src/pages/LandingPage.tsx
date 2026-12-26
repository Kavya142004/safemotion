import { Link } from "react-router-dom";
import { Brand } from "../components/Brand";
import { ExamplePlayer } from "../components/ExamplePlayer";
import { buttonClass, cx } from "../components/ui";
import { useAuth } from "../lib/auth";

const rules = [
  {
    title: "Helmet and vest",
    text: "Checked for each person alone. You choose what is needed at which camera.",
  },
  {
    title: "Distance to forklifts",
    text: "A person who walks next to a moving forklift. Drivers and parked forklifts do not count.",
  },
  {
    title: "No-entry zones",
    text: "Draw them on the picture of the camera. The position of the feet counts.",
  },
];

/** The grey reflective stripe of a safety vest. */
function Stripe() {
  return (
    <div
      aria-hidden
      className="h-5 border-y-2 border-[#b4cc0a] bg-[#c9cdc6] bg-[repeating-linear-gradient(60deg,#ffffff66_0_3px,transparent_3px_9px)]"
    />
  );
}

export function LandingPage() {
  const { user } = useAuth();
  const dark = "bg-[#181b15]! text-white! hover:bg-[#30362a]!";
  return (
    <div className="min-h-dvh bg-surface">
      <div className="bg-[#d3f015] text-[#181b15]">
        <header className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-5 py-5">
          <Brand />
          <Link
            to={user ? "/app" : "/login"}
            className="rounded-control px-4 py-2 font-semibold hover:bg-[#bfdb06]"
          >
            {user ? "Open dashboard" : "Sign in"}
          </Link>
        </header>
        <section className="mx-auto grid max-w-6xl items-center gap-x-12 gap-y-8 px-5 pt-4 pb-12 lg:grid-cols-[1fr_1.45fr] *:min-w-0">
          <div>
            <h1 className="text-5xl leading-[1.02] font-extrabold tracking-tight sm:text-6xl">
              See the risk before the accident.
            </h1>
            <p className="mt-5 max-w-md text-lg">
              SafeMotion watches a camera and tells you when somebody works
              without a helmet or vest, or comes too near to a forklift.
            </p>
            <Link
              to={user ? "/app/watch" : "/register"}
              className={cx(buttonClass(), dark, "mt-7 h-12 px-6 text-base")}
            >
              Start watching
            </Link>
          </div>
          <figure>
            <ExamplePlayer />
            <figcaption className="mt-3 text-sm">
              Real answers of our networks on pictures they never saw in
              training. Click to pause.
            </figcaption>
          </figure>
        </section>
        <Stripe />
      </div>
      <main className="mx-auto max-w-6xl px-5 py-16">
        <section className="grid gap-x-14 gap-y-8 lg:grid-cols-[1fr_1.5fr]">
          <h2 className="text-4xl leading-tight font-bold">
            Every place has its own rules
          </h2>
          <dl className="divide-y divide-line border-y border-line">
            {rules.map(({ title, text }) => (
              <div
                key={title}
                className="grid gap-1 py-5 sm:grid-cols-[14rem_1fr]"
              >
                <dt className="text-lg font-bold">{title}</dt>
                <dd className="max-w-prose text-muted">{text}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section className="mt-20 grid gap-x-14 gap-y-10 md:grid-cols-2">
          <div>
            <h2 className="text-3xl font-bold">Not every wrong second</h2>
            <p className="mt-3 text-lg">
              A risk has to last for 1.5 seconds with the same person. Then the
              safety officer gets one message, not one for every picture.
            </p>
          </div>
          <div>
            <h2 className="text-3xl font-bold">For safety, not for control</h2>
            <p className="mt-3 text-lg">
              Videos are never saved. Only one picture of each incident is kept,
              and all faces in it are hidden. Nobody is recognized by name.
            </p>
          </div>
        </section>
        <footer className="mt-20 border-t border-line pt-8 text-sm text-muted">
          <p className="max-w-prose">
            A student project, not a certified safety system. Warehouse
            pictures: Forklift Person Dataset by Nhathuyy (Apache 2.0). Training
            for helmets and vests: Construction Safety, Roboflow 100 (CC BY
            4.0). Find people: YOLOX by Megvii (Apache 2.0).
          </p>
        </footer>
      </main>
    </div>
  );
}
