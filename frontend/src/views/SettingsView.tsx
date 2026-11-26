import React, { useState, useEffect } from 'react';
import { api } from '../services/api';
import { Settings as SettingsIcon, Key, Cpu, ShieldCheck, Check, Sparkles } from 'lucide-react';

export const SettingsView: React.FC = () => {
  const [provider, setProvider] = useState('Demo Mode (Deterministic)');
  const [model, setModel] = useState('diverge-deterministic-v1');
  const [apiKey, setApiKey] = useState('');
  const [endpoint, setEndpoint] = useState('');
  const [isDemo, setIsDemo] = useState(true);
  const [savedMessage, setSavedMessage] = useState(false);

  useEffect(() => {
    async function loadConfig() {
      try {
        const config = await api.getConfig();
        setProvider(config.provider_name);
        setModel(config.model_name);
        setIsDemo(config.is_demo_mode);
        if (config.endpoint_url) setEndpoint(config.endpoint_url);
      } catch (err) {
        console.error('Failed to load settings', err);
      }
    }
    loadConfig();
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.updateConfig({
        provider_name: provider,
        model_name: model,
        api_key: apiKey || undefined,
        endpoint_url: endpoint || undefined,
        is_demo_mode: isDemo
      });
      setSavedMessage(true);
      setTimeout(() => setSavedMessage(false), 3000);
    } catch (err: any) {
      alert('Failed to save settings: ' + (err.message || err));
    }
  };

  return (
    <div className="max-w-3xl mx-auto px-4 py-8 space-y-6">
      {/* Header */}
      <div>
        <div className="flex items-center space-x-2 text-xs font-mono text-cyber-cyan">
          <SettingsIcon className="w-4 h-4" />
          <span>CONFIGURATION & LLM ADAPTERS</span>
        </div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-white mt-1">Settings & API Gateway</h1>
        <p className="text-xs text-gray-400 mt-1">
          Configure OpenAI-compatible model endpoints or utilize the zero-cost deterministic Demo Mode.
        </p>
      </div>

      <form onSubmit={handleSave} className="space-y-6">
        {/* Provider Settings */}
        <div className="glass-panel p-6 rounded-xl space-y-4">
          <div className="flex items-center justify-between pb-3 border-b border-white/5">
            <span className="text-xs font-mono text-gray-300 uppercase tracking-wider flex items-center space-x-2">
              <Cpu className="w-4 h-4 text-cyber-violet" />
              <span>Model Execution Provider</span>
            </span>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-cyber-cyan/10 text-cyber-cyan border border-cyber-cyan/30">
              {isDemo ? 'DEMO MODE ACTIVE' : 'LIVE API ACTIVE'}
            </span>
          </div>

          <div>
            <label className="block text-xs font-mono text-gray-400 mb-1">Provider Adapter</label>
            <select
              value={provider}
              onChange={(e) => {
                const val = e.target.value;
                setProvider(val);
                setIsDemo(val.includes('Demo'));
              }}
              className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
            >
              <option value="Demo Mode (Deterministic)">Demo Mode (Deterministic, Zero-API-Cost)</option>
              <option value="OpenAI">OpenAI (GPT-4o / GPT-4-Turbo)</option>
              <option value="Anthropic">Anthropic Claude (Claude 3.5 Sonnet)</option>
              <option value="Groq / Llama-3">Groq (Llama-3-70B Extreme Latency)</option>
              <option value="Custom OpenAI-Compatible">Custom OpenAI-Compatible (vLLM / Ollama)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-mono text-gray-400 mb-1">Model Name / Identifier</label>
            <input
              type="text"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-xs text-white font-mono"
            />
          </div>

          {!isDemo && (
            <>
              <div>
                <label className="block text-xs font-mono text-gray-400 mb-1">API Key</label>
                <input
                  type="password"
                  placeholder="sk-..."
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-xs text-white font-mono"
                />
                <p className="text-[10px] text-gray-500 mt-1">API keys are stored securely and never exposed in browser logs.</p>
              </div>

              <div>
                <label className="block text-xs font-mono text-gray-400 mb-1">Base Endpoint URL (Optional)</label>
                <input
                  type="text"
                  placeholder="https://api.openai.com/v1"
                  value={endpoint}
                  onChange={(e) => setEndpoint(e.target.value)}
                  className="w-full bg-space-900 border border-white/10 rounded-lg px-3 py-2 text-xs text-white font-mono"
                />
              </div>
            </>
          )}
        </div>

        {/* Security & Sandbox Notes */}
        <div className="p-4 rounded-xl bg-space-850/80 border border-white/5 space-y-2 text-xs text-gray-400">
          <span className="font-mono text-gray-300 font-bold uppercase tracking-wider block">
            Verification Engine Integrity Notice
          </span>
          <p>
            DIVERGE AI guarantees that untrusted AI-generated code is never executed directly on the host application thread. All testing takes place in isolated subprocesses with rigorous wall-clock timeout bounds.
          </p>
        </div>

        <div className="flex items-center justify-between">
          {savedMessage && (
            <span className="text-xs font-mono text-emerald-400 flex items-center space-x-1.5">
              <Check className="w-4 h-4" />
              <span>Settings updated successfully!</span>
            </span>
          )}

          <button
            type="submit"
            className="ml-auto px-5 py-2 rounded-lg bg-gradient-to-r from-cyber-violet to-cyber-cyan text-white text-xs font-semibold hover:opacity-90 transition-opacity"
          >
            Save Gateway Settings
          </button>
        </div>
      </form>
    </div>
  );
};
