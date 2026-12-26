import { ThemeSettings } from "@/components/theme-settings";
import { SettingsForm } from "@/components/settings-form";

export default function SettingsPage() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 p-4 break-keep md:p-8">
      <h1 className="text-2xl font-bold text-on-surface">설정</h1>
      <ThemeSettings />
      <SettingsForm />
    </main>
  );
}
