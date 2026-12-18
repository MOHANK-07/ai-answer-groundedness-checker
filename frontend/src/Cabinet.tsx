function Controls({ side }: { side: string }) {
  return (
    <div aria-hidden className={"controls " + side}>
      <div className="speaker" />
      <div className="deck">
        <div className="stick">
          <i />
        </div>
        <b />
        <b />
        <b />
      </div>
    </div>
  );
}
export function Cabinet() {
  return (
    <section className="cabinet">
      <Controls side="leftSide" />
      <div className="tube">
        <div className="phosphor">
          <h1>Ground Check</h1>
          <svg aria-hidden viewBox="0 0 100 80">
            <path
              d="M3 40H88M56 6L90 40L56 74"
              stroke="currentColor"
              strokeWidth="12"
              fill="none"
            />
          </svg>
        </div>
      </div>
      <Controls side="rightSide" />
    </section>
  );
}
