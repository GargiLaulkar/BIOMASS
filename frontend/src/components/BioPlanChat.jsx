import React, { useEffect, useRef, useState } from 'react';
import { Bot, LoaderCircle, MessageCircle, Send, Trash2, X } from 'lucide-react';
import { api } from '../services/api';
import './BioPlanChat.css';

const WELCOME_MESSAGE = "Hello! I'm your BioPlan AI Assistant. Ask me anything about agriculture, crop cultivation, biomass, weather insights, or how to use BioPlan AI.";

const SUGGESTED_QUESTIONS = [
  'What is biomass recovery?',
  'How does crop yield prediction work?',
  'Which season is suitable for wheat cultivation?',
  "How do I apply for a buyer's procurement request?"
];

const createWelcomeMessage = () => ({
  id: 'welcome',
  role: 'assistant',
  content: WELCOME_MESSAGE,
  isWelcome: true
});

export default function BioPlanChat() {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState(() => [createWelcomeMessage()]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    if (isOpen) {
      inputRef.current?.focus();
    }
  }, [isOpen]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, isLoading, error]);

  const getRecentHistory = (conversationMessages = messages) => conversationMessages
    .filter((message) => !message.isWelcome)
    .slice(-8)
    .map((message) => ({
      role: message.role === 'assistant' ? 'model' : 'user',
      content: message.content
    }));

  const sendMessage = async (rawMessage, isRetry = false) => {
    const message = rawMessage.trim();
    if (!message || isLoading) return;

    setError(null);
    setInput('');
    if (!isRetry) {
      setMessages((current) => [
        ...current,
        { id: `user-${Date.now()}`, role: 'user', content: message }
      ]);
    }
    setIsLoading(true);

    try {
      // A failed message is already visible in the transcript, but it belongs to
      // the current retry request rather than its preceding conversation history.
      const priorMessages = isRetry ? messages.slice(0, -1) : messages;
      const result = await api.sendChatMessage(message, getRecentHistory(priorMessages));
      const response = typeof result?.response === 'string' ? result.response.trim() : '';
      if (!response) {
        throw new Error('The assistant did not return a response. Please try again.');
      }
      setMessages((current) => [
        ...current,
        { id: `assistant-${Date.now()}`, role: 'assistant', content: response }
      ]);
    } catch (requestError) {
      setError({
        message: requestError?.message || 'Unable to reach the assistant. Please try again.',
        retryMessage: message
      });
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    sendMessage(input);
  };

  const clearChat = () => {
    if (isLoading) return;
    setMessages([createWelcomeMessage()]);
    setInput('');
    setError(null);
  };

  return (
    <div className="bioplan-chat">
      {isOpen && (
        <section className="bioplan-chat__window" aria-labelledby="bioplan-chat-title">
          <header className="bioplan-chat__header">
            <div className="bioplan-chat__heading">
              <span className="bioplan-chat__bot-icon" aria-hidden="true"><Bot size={20} /></span>
              <div>
                <h2 id="bioplan-chat-title">BioPlan AI Assistant</h2>
                <p>Your Smart Agricultural Companion</p>
              </div>
            </div>
            <div className="bioplan-chat__header-actions">
              <button type="button" className="bioplan-chat__icon-button" onClick={clearChat} disabled={isLoading} aria-label="Clear chat">
                <Trash2 size={17} />
              </button>
              <button type="button" className="bioplan-chat__icon-button" onClick={() => setIsOpen(false)} aria-label="Close BioPlan AI Assistant">
                <X size={20} />
              </button>
            </div>
          </header>

          <div className="bioplan-chat__messages" aria-live="polite" aria-busy={isLoading}>
            {messages.map((message) => (
              <div key={message.id} className={`bioplan-chat__message bioplan-chat__message--${message.role}`}>
                {message.content}
              </div>
            ))}
            {isLoading && (
              <div className="bioplan-chat__loading" role="status">
                <LoaderCircle size={17} className="bioplan-chat__spinner" aria-hidden="true" />
                Thinking…
              </div>
            )}
            {error && (
              <div className="bioplan-chat__error" role="alert">
                <span>{error.message}</span>
                <button type="button" onClick={() => sendMessage(error.retryMessage, true)} disabled={isLoading}>Retry</button>
              </div>
            )}
            {messages.length === 1 && !isLoading && (
              <div className="bioplan-chat__suggestions" aria-label="Suggested questions">
                <span>Try asking:</span>
                {SUGGESTED_QUESTIONS.map((question) => (
                  <button key={question} type="button" onClick={() => sendMessage(question)}>
                    {question}
                  </button>
                ))}
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <form className="bioplan-chat__form" onSubmit={handleSubmit}>
            <label className="bioplan-chat__sr-only" htmlFor="bioplan-chat-input">Ask a question</label>
            <textarea
              ref={inputRef}
              id="bioplan-chat-input"
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Ask about crops, biomass, or BioPlan AI…"
              maxLength={2000}
              rows={2}
              disabled={isLoading}
            />
            <button type="submit" className="bioplan-chat__send" disabled={isLoading || !input.trim()} aria-label="Send message">
              <Send size={19} />
            </button>
          </form>
        </section>
      )}

      <button
        type="button"
        className="bioplan-chat__launcher"
        onClick={() => setIsOpen((open) => !open)}
        aria-label={isOpen ? 'Close BioPlan AI Assistant' : 'Open BioPlan AI Assistant'}
        aria-expanded={isOpen}
      >
        {isOpen ? <X size={25} /> : <MessageCircle size={26} />}
      </button>
    </div>
  );
}
