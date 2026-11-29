import React from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { errorMessage } from '../utils/apiError';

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

  static getDerivedStateFromError(error: unknown): State {
    return {
      hasError: true,
      errorMessage: errorMessage(error, 'Unexpected rendering error'),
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
        <div className="rounded-lg border border-slate-700/60 bg-red-50/40 p-5 h-full flex flex-col items-center justify-center text-center gap-2.5 min-h-[180px]">
          <div className="p-2 rounded-full bg-red-100 border border-red-200 text-red-700">
            <AlertTriangle className="w-5 h-5" />
          </div>
          <div className="text-xs font-semibold text-slate-900">
            {this.props.panelName || 'Panel'} encountered a rendering fault
          </div>
          <div className="text-[11px] text-slate-600 max-w-md truncate" title={this.state.errorMessage}>
            {this.state.errorMessage}
          </div>
          <button
            type="button"
            onClick={this.handleRecover}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium transition-colors shadow-xs"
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
