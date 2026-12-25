import { Component, type ErrorInfo, type ReactNode } from "react";

interface Props {
  children: ReactNode;
  fallback: ReactNode;
}

interface State {
  fallo: boolean;
}

export default class ChartErrorBoundary extends Component<Props, State> {
  state: State = { fallo: false };

  static getDerivedStateFromError(): State {
    return { fallo: true };
  }

  componentDidCatch(_error: Error, _info: ErrorInfo): void {
    this.setState({ fallo: true });
  }

  componentDidUpdate(prev: Props): void {
    if (prev.children !== this.props.children && this.state.fallo) {
      this.setState({ fallo: false });
    }
  }

  render() {
    if (this.state.fallo) return this.props.fallback;
    return this.props.children;
  }
}
