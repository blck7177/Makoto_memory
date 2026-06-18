export function TypingIndicator() {
  return (
    <div className="flex items-start gap-3 animate-in fade-in-0 slide-in-from-bottom-2">
      {/* Avatar placeholder for consistency with MessageBubble */}
      <div className="w-8 h-8 rounded-full overflow-hidden shrink-0">
        <img 
          src="/headshot.png" 
          alt="AI Avatar" 
          className="w-full h-full object-cover"
        />
      </div>
      
      {/* Message bubble with typing dots - made more compact */}
      <div className="inline-block">
        <div className="rounded-lg px-3 py-2 bg-muted inline-flex items-center">
          <div className="flex gap-1 items-center">
            <div className="typing-dot w-2 h-2 bg-muted-foreground/60 rounded-full" style={{ animationDelay: '0ms' }}></div>
            <div className="typing-dot w-2 h-2 bg-muted-foreground/60 rounded-full" style={{ animationDelay: '150ms' }}></div>
            <div className="typing-dot w-2 h-2 bg-muted-foreground/60 rounded-full" style={{ animationDelay: '300ms' }}></div>
          </div>
        </div>
      </div>
    </div>
  )
}