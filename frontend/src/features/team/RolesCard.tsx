import { Icon } from "../../components/Icon.tsx";
import { Frame, FrameHeader, FramePanel, FrameTitle } from "../../components/ui/Frame.tsx";
import { strings } from "../../strings/index.ts";

const { team, session } = strings;
const ROLES = ["manager", "owner"] as const;

/** The two roles side by side, so nobody has to try what a colleague may do. */
export function RolesCard() {
  return (
    <Frame>
      <FrameHeader>
        <FrameTitle>{team.roles.title}</FrameTitle>
      </FrameHeader>
      <FramePanel className="px-0 py-1">
        <table className="w-full border-collapse text-left">
          <thead>
            <tr className="border-b text-[0.8125rem] text-muted-foreground">
              <td />
              {ROLES.map((role) => (
                <th key={role} scope="col" className="w-20 px-2 py-2.5 text-center font-semibold">
                  {session.roles[role]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {team.roles.rights.map(({ text, managers }) => (
              <tr key={text} className="border-b last:border-b-0">
                <th scope="row" className="py-2.5 pr-2 pl-5 font-normal max-sm:pl-4">
                  {text}
                </th>
                <Right isAllowed={managers} />
                <Right isAllowed />
              </tr>
            ))}
          </tbody>
        </table>
      </FramePanel>
    </Frame>
  );
}

function Right({ isAllowed }: { isAllowed: boolean }) {
  return (
    <td className="px-2 text-center align-middle">
      <span
        className={isAllowed ? "inline-flex text-success-foreground" : "inline-flex text-faint"}
      >
        {isAllowed ? <Icon name="check" /> : <span aria-hidden="true">–</span>}
        <span className="visually-hidden">{isAllowed ? team.roles.yes : team.roles.no}</span>
      </span>
    </td>
  );
}
