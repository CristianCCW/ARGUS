// "Ask ARGUS": matches a question to a prepared topic and fills in the saved numbers.
// No language model. An unknown question gets a list of what it can answer.
{
  const claim = (title) => findings().find((finding) => finding.title.startsWith(title));
  const fromClaim = (title) => () => {
    const { verdict, text } = claim(title);
    return `${verdict[1]}. ${text}`;
  };
  const list = (kind) => () =>
    findings()
      .filter(({ verdict }) => verdict === kind)
      .map(({ title }) => title)
      .join(". ") + ".";
  const clean = triage.total - triage.positive;
  const count = (value) => value.toLocaleString("en-US");

  // Words that point to a topic. The first topic wins a tie.
  const TOPICS = [
    {
      ask: "What is ARGUS?",
      words: "project program app about purpose goal point overview introduce",
      answer: () =>
        "A research prototype that plans where an ultrasound probe should read next, so that damage " +
        "inside a composite panel can be mapped from few readings. It also tests whether photographs, " +
        "dents and X-rays can reveal damage, and it lists the tests that failed.",
      source: "README.md",
      tab: "airTab",
    },
    {
      ask: "Does edge search beat a grid?",
      words: "edge search grid beat better scan ultrasound strategy coupon best probe route follow compare",
      answer: fromClaim("Follow the damage edge"),
      source: "results/ultrasound.json",
      tab: "scanTab",
    },
    {
      ask: "Where does ARGUS fail?",
      words: "fail failure wrong weakness bad worst broke lose lost mistake limitation limit problem",
      answer: () =>
        findings()
          .filter(({ verdict }) => verdict === FAILED)
          .map(({ title, text }) => `${title}: ${text}`)
          .join(" ") + ` Unsettled: ${list(PARTLY)()}`,
      source: "results folder, one file per test",
      tab: "homeTab",
    },
    {
      ask: "What held up?",
      words: "held success win work good strong strength proven confirmed summary result overall main finding",
      answer: () => `These held up: ${list(HELD)()}`,
      source: "results folder, one file per test",
      tab: "homeTab",
    },
    {
      ask: "Does it work on a new material?",
      words: "glass fibre fiber material new laminate ballistic panel nine simulated generalize transfer",
      answer: fromClaim("Edge search on another lab"),
      source: "results/glass.json",
      tab: "scanTab",
    },
    {
      ask: "Is it safe to use on an aircraft?",
      words: "safe safety aircraft plane fly flight certified faa real inspect inspection maintenance airline",
      answer: () =>
        "No. ARGUS has never inspected an aircraft. It is a research prototype tested on lab " +
        "coupons, factory photographs and public datasets.",
      source: "README.md",
      tab: "homeTab",
    },
    {
      ask: "How far does the probe have to move?",
      words: "travel move movement distance far time fast faster slow slower speed cost millimetre robot long",
      answer: fromClaim("Shorten the probe"),
      source: "results/distance.json and results/travel.json",
      tab: "scanTab",
    },
    {
      ask: "What about stiffened panels?",
      words: "stiffened stiffener stringer flange structure curved complex demonstrator",
      answer: fromClaim("Edge search on a stiffened"),
      source: "results/panel.json and results/structure.json",
      tab: "scanTab",
    },
    {
      ask: "Can a dent show hidden damage?",
      words: "dent depth shape radius hidden thickness plate size estimate",
      answer: () =>
        `Yes for familiar plates: ${claim("Read the whole dent").text} On a new plate thickness it ` +
        `failed: ${claim("Use dent shape").text}`,
      source: "results/dent.json",
      tab: "dentTab",
    },
    {
      ask: "How good is the surface AI?",
      words:
        "surface ai photo photograph picture network neural unet vision camera image defect model " +
        "machine learning deep benchmark kolektor",
      answer: () => `${claim("Train a stronger network").text} ${claim("Move the surface model").text}`,
      source: "results/benchmark.json and results/blind.json",
      tab: "visionTab",
    },
    {
      ask: "How often is it a false alarm?",
      words: "false alarm positive clean mistake flag wrongly",
      answer: () =>
        `The U-Net in this app marks at least one false pixel on ${bench.falseViews.unet} of ` +
        `${clean} clean photographs. Extra Trees does so on ${bench.falseViews.forest}.`,
      source: "results/unet.csv and results/forest.csv",
      tab: "visionTab",
    },
    {
      ask: "Can it read X-rays?",
      words: "xray xrays ray rays radiograph weld contrast ct",
      answer: () =>
        `${claim("Let the surface network rank").text} These are weld images. The locked X-ray test ` +
        "of five composite panels has not been run.",
      source: "results/radiograph.json and results/weld.json",
      tab: "xrayTab",
    },
    {
      ask: "Does the camera help the probe?",
      words: "camera cue guide help misleading trust bayesian",
      answer: fromClaim("Let a camera guide"),
      source: "results/ultrasound.json",
      tab: "scanTab",
    },
    {
      ask: "How does edge search work?",
      words: "edge search gaussian process algorithm explain method uncertainty math",
      answer: () =>
        "It keeps a map of likely damage with an uncertainty for every cell, a Gaussian process. " +
        "Each new reading goes where the map is both uncertain and close to the line between " +
        "damaged and sound. It never sees a cell before reading it.",
      source: "src/ultrasound.py",
      tab: "scanTab",
    },
    {
      ask: "What data does it use?",
      words: "data dataset real public source sample image how many big large size number train come",
      answer: () =>
        "Real, public research data. The main sets are ultrasound scans of " +
        `${scans.demos.length / 3} carbon-fiber test coupons and one stiffened panel, ` +
        `${dents.dev + dents.test} measured dents, ${glassTest.specimens.length} glass-fiber panels, ` +
        `${count(xrResult.n)} weld X-rays, and factory photographs, with ${count(bench.blind.unet.images)} ` +
        "in the blind test. Two things are simulated: the camera cue, and the probe readings on the " +
        "glass-fiber panels. The aircraft is a drawing.",
      source: "docs/DATA.md",
      tab: "homeTab",
    },
    {
      ask: "What do the scores mean?",
      words: "score iou overlap mean metric accurate accuracy measure number percent intersection union",
      answer: () =>
        "Overlap, or IoU, is the area that the map and the reference both mark, divided by the area " +
        `that either marks. 1 is perfect. Edge search averages ${edgeSearch.mean.toFixed(3)} from 24 ` +
        `readings and a regular grid ${regularGrid.mean.toFixed(3)}. Reading all 256 cells gives only ` +
        `${scans.ceiling.toFixed(3)}, because the reference is a separate scan.`,
      source: "results/ultrasound.json",
      tab: "scanTab",
    },
    {
      ask: "How does ultrasound find damage?",
      words: "ultrasound ultrasonic sound echo wave pulse sensor probe find detect damage crack back wall",
      answer: () =>
        "A probe sends a short sound pulse into the panel and listens for the echo from the back " +
        "wall. Where plies have come apart, the sound is blocked and that echo gets weaker. ARGUS " +
        "works on finished scans from public data. It does not control a probe.",
      source: "src/ultrasound.py",
      tab: "scanTab",
    },
    {
      ask: "Why composites?",
      words: "why composite carbon ply plies impact dropped invisible crack matter important laminate",
      answer: () =>
        "Many newer airliners use carbon-fiber composites. An impact, such as a dropped tool, can " +
        "split the layers inside while the surface shows almost nothing, so the damage has to be " +
        "looked for.",
      source: "README.md",
      tab: "airTab",
    },
    {
      ask: "How was it built?",
      words:
        "built build made code program programming language python javascript software library " +
        "source tool written",
      answer: () =>
        "The studies are Python programs with NumPy, SciPy, scikit-learn and PyTorch. This page is " +
        "plain JavaScript and WebGL in one file that works offline. The code is in the src and app " +
        "folders of the project, and the tests compare this page with Python.",
      source: "docs/REPRODUCE.md",
      tab: "homeTab",
    },
    {
      ask: "How do I know you did not cheat?",
      words: "cheat tune tuned blind locked fingerprint hash protocol honest prove rules fair overfit",
      answer: () =>
        "The rules and programs of the main tests were fingerprinted with SHA-256 before scoring, " +
        "and a test checks that they have not changed. The times come from my own log, so no third " +
        "party confirms them.",
      source: "protocols/fingerprints.txt",
      tab: "homeTab",
    },
    {
      ask: "What has not been done?",
      words: "next todo unfinished future missing plan done remaining",
      answer: () =>
        "The locked X-ray test of five composite panels still needs about 50 GB of data. Its program " +
        "passed a rehearsal on a sixth panel that was already open. Nobody " +
        "outside this project has repeated the results, and nothing was measured on an aircraft.",
      source: "protocols/XRAY_AMENDMENT.md",
      tab: "homeTab",
    },
  ];

  // Words that say nothing about the topic.
  const COMMON = new Set(
    (
      "a about am an and any are argus at be been but can could did do does for from had has have he " +
      "how i if in is it its just like make me much my not of on or please really she so some tell " +
      "than that the their them then there these they this to use used using very was we were what " +
      "whats when which who will with would you your"
    ).split(" "),
  );
  /** The meaningful words of a text without their endings: "moves" and "moving" both give "mov". */
  const roots = (text) =>
    (text.toLowerCase().replace(/'/g, "").match(/[a-z]+/g) ?? [])
      .filter((word) => !COMMON.has(word))
      .map((word) => word.replace(/(ing|ed|es|(?<!s)s)$/, "").replace(/e$/, ""));
  const known = TOPICS.map(({ ask, words }) => [new Set(roots(words)), new Set(roots(ask))]);

  /** The topic that shares the most words with a question, or undefined. */
  function findTopic(question) {
    const exact = TOPICS.find(({ ask }) => ask === question);
    if (exact) return exact;
    const asked = [...new Set(roots(question))];
    if (!asked.length && question.trim()) return TOPICS[0]; // such as "what is this"
    // A word that fits many topics says less about each of them.
    const share = asked.map((word) => 1 / Math.max(1, known.filter(([words]) => words.has(word)).length));
    const points = known.map(([words, title]) =>
      asked.reduce((sum, word, i) => sum + share[i] * (2 * words.has(word) + title.has(word)), 0),
    );
    const best = Math.max(...points);
    return best ? TOPICS[points.indexOf(best)] : undefined;
  }

  // Only voices stored on this device. Others would send the text to a server.
  const speech = "speechSynthesis" in window ? speechSynthesis : null;
  let aloud = false;
  function speak(text) {
    if (!speech) return;
    speech.cancel();
    const voices = speech.getVoices().filter((voice) => voice.localService);
    const voice = voices.find(({ lang }) => lang.startsWith("en")) ?? voices[0];
    if (!aloud || !voice) return;
    const words = new SpeechSynthesisUtterance(text);
    words.voice = voice;
    speech.speak(words);
  }

  function reply(question) {
    const topic = findTopic(question);
    const title = document.createElement("h3");
    const text = document.createElement("p");
    if (!topic) {
      title.textContent = "I have no saved answer for that";
      text.textContent = "Try one of the questions below.";
      $("askAnswer").replaceChildren(title, text);
      return;
    }
    title.textContent = topic.ask;
    text.textContent = topic.answer();
    const go = document.createElement("button");
    go.textContent = "Show the evidence";
    go.onclick = () => {
      $("ask").close();
      show(topic.tab);
    };
    const source = document.createElement("p");
    source.className = "fine";
    source.textContent = `Source: ${topic.source}`;
    $("askAnswer").replaceChildren(title, text, go, source);
    speak(text.textContent);
  }

  function openAsk() {
    if (!$("ask").open) $("ask").showModal();
    $("askText").focus();
  }

  for (const { ask } of TOPICS) {
    const button = document.createElement("button");
    button.textContent = ask;
    button.onclick = () => {
      $("askText").value = ask;
      reply(ask);
      $("ask").scrollTo({ top: 0, behavior: calm ? "auto" : "smooth" });
    };
    $("askMore").append(button);
  }
  $("askOpen").onclick = openAsk;
  $("askClose").onclick = () => $("ask").close();
  $("ask").onclose = () => speech?.cancel();
  $("askForm").onsubmit = (event) => {
    event.preventDefault();
    reply($("askText").value);
  };
  $("askVoice").hidden = !speech;
  $("askVoice").onclick = () => {
    aloud = !aloud;
    $("askVoice").setAttribute("aria-pressed", String(aloud));
    if (!aloud) speech?.cancel();
  };
  document.addEventListener("keydown", (event) => {
    const typing = /^(INPUT|SELECT|TEXTAREA)$/.test(event.target.tagName) && event.target.type !== "range";
    const shortcut = event.ctrlKey || event.metaKey || event.altKey;
    if (event.key === "/" && !typing && !shortcut && !$("ask").open) {
      event.preventDefault();
      openAsk();
    }
  });
}
