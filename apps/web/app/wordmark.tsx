const awning = [
  { letter: "K", size: ".75em", drop: ".20em" },
  { letter: "I", size: ".86em", drop: ".12em" },
  { letter: "R", size: ".96em", drop: ".04em" },
  { letter: "A", size: "1.08em", drop: "0" },
  { letter: "N", size: ".94em", drop: ".05em" },
  { letter: "A", size: ".78em", drop: ".18em" },
];

export function Wordmark() {
  return <span className="wordmark" role="img" aria-label="KiranaPulse">
    <span className="wordmark-top" aria-hidden="true">
      {awning.map(({ letter, size, drop }, index) =>
        <span key={index} style={{ fontSize: size, marginTop: drop }}>{letter}</span>,
      )}
    </span>
    <span className="wordmark-base" aria-hidden="true">PULSE</span>
  </span>;
}
