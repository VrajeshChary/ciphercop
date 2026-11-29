import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

interface Props {
  panelName?: string;
  children: React.ReactNode;
}

interface State {
  hasError: boolean;
  errorMessage: string;
}

export class ErrorBoundary extends React.Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error: Error): State {
    return {
      hasError: true,
      errorMessage: error?.message || 'Unexpected rendering error',
    };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    console.error(`[ErrorBoundary:${this.props.panelName || 'Panel'}]`, error, info);
  }

  handleRecover = () => {
    this.setState({ hasError: false, errorMessage: '' });
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="card-panel p-5 flex flex-col items-center justify-center text-center gap-2.5 bg-red-50/40 border-red-200 min-h-[160px]">
          <AlertTriangle className="w-6 h-6 text-red-600" />
          <div className="text-xs font-semibold text-slate-900">
            {this.props.panelName || 'Panel'} encountered a rendering error
          </div>
          <div className="text-[11px] text-slate-600 max-w-md truncate">
            {this.state.errorMessage}
          </div>
          <button
            onClick={this.handleRecover}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Recover Panel</span>
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
