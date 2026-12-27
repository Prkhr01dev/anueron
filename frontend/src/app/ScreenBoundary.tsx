import { Component, type ReactNode } from "react";
import { Button } from "../components/Button.tsx";
import { EmptyState } from "../components/EmptyState.tsx";
import { Page } from "../components/Page.tsx";
import { strings } from "../strings/index.ts";

interface ScreenBoundaryProps {
  /** Another one is another screen, which gets its own chance. */
  address: string;
  children: ReactNode;
}

interface State {
  hasFailed: boolean;
}

const { broken } = strings.shell;

/**
 * Stands in for a screen that could not be drawn, such as in a tab that is older than the server.
 * Everything around it goes on working. React has no hook for this.
 */
export class ScreenBoundary extends Component<ScreenBoundaryProps, State> {
  override state: State = { hasFailed: false };

  static getDerivedStateFromError(): State {
    return { hasFailed: true };
  }

  override componentDidUpdate({ address }: ScreenBoundaryProps): void {
    if (this.state.hasFailed && address !== this.props.address) this.setState({ hasFailed: false });
  }

  override render(): ReactNode {
    if (!this.state.hasFailed) return this.props.children;
    return (
      <Page title={broken.title}>
        <div role="alert">
          <EmptyState icon="warning" text={broken.text}>
            <Button look="dark" onClick={() => location.reload()}>
              {broken.reload}
            </Button>
          </EmptyState>
        </div>
      </Page>
    );
  }
}
