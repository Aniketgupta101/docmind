export const metadata = {
  title: "DocuMind — RAG Document Q&A",
  description: "Ask questions about your PDFs and get cited answers.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body style={{ margin: 0, fontFamily: "system-ui, sans-serif", background: "#0b0d10", color: "#e6e6e6" }}>
        {children}
      </body>
    </html>
  );
}
