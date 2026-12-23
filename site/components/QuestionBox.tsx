"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import type { Run } from "@/lib/types";

/** A search box over the recorded questions, because the models can't answer new ones here yet. */
export function QuestionBox({
  questions,
  selected,
  onRun,
}: {
  questions: Run[];
  selected: Run;
  onRun: (id: string) => void;
}) {
  const id = useId();
  const [text, setText] = useState(selected.question);
  const [typed, setTyped] = useState(false);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const list = useRef<HTMLUListElement>(null);

  useEffect(() => {
    setText(selected.question);
    setTyped(false);
  }, [selected]);

  const matches = useMemo(() => {
    if (!typed) return questions;
    const words = text.toLowerCase().split(/\W+/).filter(Boolean);
    return questions.filter((run) => {
      const question = run.question.toLowerCase();
      return words.every((word) => question.includes(word));
    });
  }, [questions, text, typed]);

  useEffect(() => {
    if (open && active >= 0) {
      list.current?.children[active]?.scrollIntoView({ block: "nearest" });
    }
  }, [open, active]);

  function show() {
    if (open) return;
    setOpen(true);
    setActive(typed ? 0 : questions.indexOf(selected));
  }

  function close() {
    setOpen(false);
    setText(selected.question);
    setTyped(false);
  }

  function run(question: Run | undefined) {
    if (!question) return;
    setOpen(false);
    setText(question.question);
    setTyped(false);
    onRun(question.id);
  }

  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (!open) return show();
      const step = event.key === "ArrowDown" ? 1 : -1;
      if (matches.length) setActive((active + step + matches.length) % matches.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      run(open ? matches[active] : selected);
    } else if (event.key === "Escape" && open) {
      close();
    }
  }

  return (
    <div
      className="relative"
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) close();
      }}
    >
      <label htmlFor={id} className="mb-1.5 block font-semibold">
        Search {questions.length} recorded questions
      </label>
      <div className="flex overflow-hidden rounded-card border-2 border-ink bg-surface focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-tuned-model">
        <input
          id={id}
          type="text"
          role="combobox"
          aria-expanded={open}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={open && matches[active] ? `${id}-${active}` : undefined}
          autoComplete="off"
          spellCheck={false}
          className="min-w-0 flex-1 bg-transparent px-3 py-3 text-base outline-none"
          value={text}
          onFocus={(event) => event.target.select()}
          onClick={show}
          onChange={(event) => {
            setText(event.target.value);
            setTyped(true);
            setOpen(true);
            setActive(0);
          }}
          onKeyDown={onKeyDown}
        />
        <button
          type="button"
          className="shrink-0 cursor-pointer bg-ink px-5 font-semibold text-on-ink transition-colors duration-150 hover:bg-tuned-model disabled:cursor-not-allowed disabled:bg-line-strong"
          disabled={open && !matches[active]}
          onClick={() => run(open ? matches[active] : selected)}
        >
          Replay
        </button>
      </div>
      {open && (
        <div className="absolute inset-x-0 top-full z-20 mt-1 overflow-hidden rounded-card border border-ink bg-surface shadow-[0_8px_24px_rgb(22_33_30/0.16)]">
          <ul
            ref={list}
            id={`${id}-list`}
            role="listbox"
            aria-label="Recorded questions"
            className="max-h-72 overflow-y-auto"
          >
            {matches.map((question, index) => (
              <li
                key={question.id}
                id={`${id}-${index}`}
                role="option"
                aria-selected={index === active}
                className={`cursor-pointer px-3 py-2 text-[15px] leading-snug ${index === active ? "bg-lit text-on-lit" : ""}`}
                onMouseMove={() => setActive(index)}
                // Keep focus in the text box, or its blur would close the list before the click.
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => run(question)}
              >
                {question.question}
              </li>
            ))}
          </ul>
          {matches.length === 0 && (
            <p className="px-3 py-3 text-[15px]">
              No recorded question matches that. The models can’t answer new questions here yet, so
              try a single word, or clear the box to see the full list.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
