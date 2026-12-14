import { AuthPanel } from "@/components/auth-panel";

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-10 p-8">
      <div className="text-center">
        <h1 className="text-4xl font-bold tracking-tight">CodeSense</h1>
        <p className="mt-2 text-zinc-500">AI code reviews for your GitHub pull requests</p>
      </div>
      <AuthPanel />
    </main>
  );
}
