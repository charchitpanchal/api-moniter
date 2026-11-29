import { Link } from "react-router-dom";
import { Zap, Home, ArrowLeft } from "lucide-react";

export default function NotFound() {
  return (
    <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center px-4 text-center">
      <div className="w-12 h-12 rounded-2xl bg-indigo-600/20 text-indigo-400 flex items-center justify-center mb-6 border border-indigo-500/30">
        <Zap className="w-6 h-6" />
      </div>

      <span className="text-xs font-mono font-bold text-indigo-400 uppercase tracking-widest mb-2">
        Error 404
      </span>
      <h1 className="text-4xl sm:text-5xl font-extrabold text-white mb-4">
        Page not found
      </h1>
      <p className="text-slate-400 text-sm max-w-md mx-auto mb-8">
        The requested resource, monitor or route does not exist or may have been deleted.
      </p>

      <div className="flex gap-4">
        <Link
          to="/dashboard"
          className="inline-flex items-center gap-2 bg-indigo-600 hover:bg-indigo-500 text-white font-semibold text-xs px-5 py-2.5 rounded-xl transition shadow-md shadow-indigo-600/20"
        >
          <Home className="w-4 h-4" />
          <span>Dashboard</span>
        </Link>
        <Link
          to="/"
          className="inline-flex items-center gap-2 border border-slate-800 bg-slate-900 hover:bg-slate-800 text-slate-300 font-semibold text-xs px-5 py-2.5 rounded-xl transition"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Home Page</span>
        </Link>
      </div>
    </div>
  );
}
