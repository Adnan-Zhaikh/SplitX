import MemberAvatar from "./MemberAvatar";

export interface DashboardHeaderProps {
  name: string;
  avatarUrl?: string | null;
}

export default function DashboardHeader({ name, avatarUrl }: DashboardHeaderProps) {
  return (
    <header className="flex items-center gap-5">
      <MemberAvatar name={name} avatarUrl={avatarUrl} size="lg" />
      <div>
        <h2 className="text-2xl font-bold text-navy-900 lg:text-3xl">
          Welcome back, {name}! <span aria-hidden="true">👋</span>
        </h2>
        <p className="mt-1 text-slate-500">Manage your expenses and split bills with your friends effortlessly.</p>
      </div>
    </header>
  );
}
