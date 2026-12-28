import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { announce } from "../../app/announce.ts";
import { navigate, useSearchParam } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { refusalOf, type Refusal } from "../../components/fileImport/file.ts";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";
import { hasEverCalledQuery } from "../dashboard/starting.ts";
import type { FileKind } from "./assistant.ts";
import { readyQuestions } from "./chat.ts";
import { ChatHistory, NEW_CHAT_HREF } from "./ChatHistory.tsx";
import { Composer } from "./Composer.tsx";
import { Conversation } from "./Conversation.tsx";
import { FirstVisit } from "./FirstVisit.tsx";
import { Glance, Now } from "./Now.tsx";
import { useSetup } from "./queries.ts";
import { nextStep } from "./setup.ts";
import { NextStep, SetupGuide, type StepActions } from "./SetupGuide.tsx";
import { useChat } from "./useChat.ts";

const { common, files, home } = strings;

export function HomePage() {
  const isOwner = useUser().role === "owner";
  const client = useQueryClient();
  const setup = useSetup();
  const { steps } = setup;
  const chat = useChat();
  const box = useRef<HTMLTextAreaElement>(null);
  const picker = useRef<HTMLInputElement>(null);
  /** What a step asked for. The next file that is chosen is of this kind. */
  const wanted = useRef<FileKind | null>(null);
  const [refusal, setRefusal] = useState<Refusal | null>(null);
  const [isOver, setIsOver] = useState(false);
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);

  const hasMessages = Boolean(chat.history.data?.length) || chat.sending !== null;
  const isSetupKnown = steps !== undefined || setup.error !== null;
  const isSettled = chat.history.isError || (chat.history.isSuccess && isSetupKnown);
  // Only an owner can publish a playbook, so only an owner is asked to describe one.
  const isFirst =
    isOwner && isSettled && !hasMessages && steps?.every(({ isDone }) => !isDone) === true;

  const isFresh = isSettled && !hasMessages;
  const ever = useQuery(hasEverCalledQuery);
  const questions = readyQuestions(ever.data ?? (ever.isError || undefined), isOwner);

  const [asksNew] = useSearchParam("new");
  const wantsBox = useRef(false);
  useEffect(() => {
    if (asksNew) {
      wantsBox.current = true;
      navigate(NEW_CHAT_HREF, { replace: true });
    } else if (wantsBox.current && isSettled) {
      // Only now is it known which of the two boxes is drawn.
      wantsBox.current = false;
      box.current?.focus();
    }
  }, [asksNew, isSettled]);

  function finish(text: string): void {
    announce(text);
    // Whatever it changed is counted somewhere: in a list, the steps or the figures.
    void client.invalidateQueries({ predicate: ({ queryKey }) => queryKey[0] !== "assistant" });
  }

  function attach(file: File): void {
    const refused = refusalOf(file);
    setRefusal(refused);
    if (!refused) chat.attach({ file, kind: wanted.current });
    wanted.current = null;
    box.current?.focus();
  }

  function write(text: string): void {
    chat.type(text);
    box.current?.focus();
  }

  function send(): void {
    setRefusal(null);
    chat.submit();
  }

  const actions: StepActions = {
    onDescribe: () => box.current?.focus(),
    onAddPeople: () => {
      wanted.current = "contacts";
      picker.current?.click();
    },
    onLaunch: () => write(home.setup.launchText),
  };
  const next = isOwner && steps ? nextStep(steps) : undefined;
  const guide = next && steps && <SetupGuide steps={steps} {...actions} />;
  const composer = (
    <>
      {refusal && <Notice tone="danger">{files[refusal]}</Notice>}
      <Composer
        chat={chat}
        box={box}
        picker={picker}
        isFirst={isFirst}
        onSend={send}
        onFile={isOwner ? attach : undefined}
      />
    </>
  );

  return (
    <Page
      title={home.title}
      isFullWidth
      aside={
        !isFirst && (
          <>
            <Button disabled={chat.sending !== null} onClick={() => setIsHistoryOpen(true)}>
              {home.history.title}
            </Button>
            {hasMessages && (
              <Button isBusy={chat.sending !== null} onClick={() => navigate(NEW_CHAT_HREF)}>
                {home.newChat}
              </Button>
            )}
          </>
        )
      }
    >
      <div
        className="home"
        onDragOver={(event) => {
          if (!isOwner || !event.dataTransfer.types.includes("Files")) return;
          event.preventDefault();
          setIsOver(true);
        }}
        onDragLeave={({ currentTarget, relatedTarget }) => {
          if (!(relatedTarget instanceof Node && currentTarget.contains(relatedTarget))) {
            setIsOver(false);
          }
        }}
        onDrop={(event) => {
          if (!isOwner) return;
          setIsOver(false);
          // A card that takes files itself has had this one already.
          if (event.defaultPrevented) return;
          event.preventDefault();
          const file = event.dataTransfer.files[0];
          if (file) attach(file);
        }}
      >
        {isFirst ? (
          <FirstVisit composer={composer} guide={guide} onUse={write} />
        ) : (
          <div className="chat-columns">
            <section className={isFresh ? "chat fresh" : "chat"} aria-label={home.chat}>
              <div className="thread">
                {!isSettled && <Bones lines={8} />}
                {isFresh && (
                  <div className="welcome">
                    <h2>{home.welcome.title}</h2>
                    <p className="muted">{home.welcome.text}</p>
                  </div>
                )}
                <Conversation
                  chat={chat}
                  questions={questions}
                  onSuggestion={write}
                  onAsk={chat.say}
                  onDone={finish}
                />
              </div>
              <div className="dock">
                {next && <NextStep step={next} {...actions} />}
                {isOwner && setup.error && (
                  <Notice tone="attention">
                    <p>{home.setup.failed}</p>
                    <Button size="small" isBusy={setup.isFetching} onClick={setup.refetch}>
                      {common.tryAgain}
                    </Button>
                  </Notice>
                )}
                {composer}
              </div>
              {isFresh && (
                <div className="fresh-more">
                  <ul className="ideas" aria-label={home.questions}>
                    {questions.map((text) => (
                      <li key={text}>
                        <Button size="small" onClick={() => chat.say(text)}>
                          {text}
                        </Button>
                      </li>
                    ))}
                  </ul>
                  <Glance />
                </div>
              )}
            </section>
            <aside className="now" aria-label={home.now.label}>
              <Now guide={guide} />
            </aside>
          </div>
        )}
        {isOver && <p className="drop-here">{home.composer.drop}</p>}
      </div>
      {isHistoryOpen && (
        <ChatHistory
          current={chat.id}
          onClose={() => setIsHistoryOpen(false)}
          onCurrentDeleted={() => {
            setIsHistoryOpen(false);
            navigate(NEW_CHAT_HREF, { replace: true });
          }}
        />
      )}
    </Page>
  );
}
