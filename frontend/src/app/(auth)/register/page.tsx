"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { Lock, Mail, UserRound } from "lucide-react";
import Button from "@/components/common/Button";
import Input from "@/components/common/Input";
import { useAuth } from "@/hooks/useAuth";
import { ApiError } from "@/lib/api";
import { MIN_PASSWORD_LENGTH, isValidEmail } from "@/lib/auth";
import { getPostLoginRedirect } from "@/lib/redirect";

type Field = "name" | "email" | "password" | "confirmPassword";
type FieldErrors = Partial<Record<Field, string>>;

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirmPassword: "" });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [loginHref, setLoginHref] = useState("/login");
  useEffect(() => {
    // Carry ?next=... across between login and register.
    setLoginHref(`/login${window.location.search}`);
  }, []);

  const update = (field: Field) => (event: React.ChangeEvent<HTMLInputElement>) =>
    setForm((current) => ({ ...current, [field]: event.target.value }));

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const next: FieldErrors = {};
    if (!form.name.trim()) next.name = "Enter your name.";
    if (!form.email.trim()) next.email = "Enter your email address.";
    else if (!isValidEmail(form.email)) next.email = "Enter a valid email address.";
    if (form.password.length < MIN_PASSWORD_LENGTH)
      next.password = `Use at least ${MIN_PASSWORD_LENGTH} characters.`;
    if (form.confirmPassword !== form.password) next.confirmPassword = "Passwords don't match.";
    setErrors(next);
    setFormError(null);
    if (Object.keys(next).length > 0) return;

    setSubmitting(true);
    try {
      // Registration signs the new user in, so go straight to the dashboard.
      await register({ name: form.name.trim(), email: form.email.trim(), password: form.password });
      router.replace(getPostLoginRedirect());
    } catch (error) {
      const apiError = error instanceof ApiError ? error : null;
      setErrors({
        name: apiError?.fieldErrors.name?.[0],
        email: apiError?.fieldErrors.email?.[0],
        password: apiError?.fieldErrors.password?.[0],
      });
      setFormError(apiError?.message ?? "Something went wrong. Try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <h1 className="text-3xl font-bold text-navy-900">Create your account</h1>
      <p className="mt-2 text-slate-500">Start splitting expenses with your friends in a minute.</p>

      <form onSubmit={handleSubmit} noValidate className="mt-8 space-y-5">
        {formError && (
          <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {formError}
          </div>
        )}
        <Input
          label="Full name"
          autoComplete="name"
          placeholder="Your name"
          leftIcon={<UserRound className="h-5 w-5" aria-hidden="true" />}
          value={form.name}
          onChange={update("name")}
          error={errors.name}
        />
        <Input
          label="Email"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          leftIcon={<Mail className="h-5 w-5" aria-hidden="true" />}
          value={form.email}
          onChange={update("email")}
          error={errors.email}
        />
        <Input
          label="Password"
          type="password"
          autoComplete="new-password"
          placeholder="Create a password"
          hint={`At least ${MIN_PASSWORD_LENGTH} characters.`}
          leftIcon={<Lock className="h-5 w-5" aria-hidden="true" />}
          value={form.password}
          onChange={update("password")}
          error={errors.password}
        />
        <Input
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          placeholder="Re-enter your password"
          leftIcon={<Lock className="h-5 w-5" aria-hidden="true" />}
          value={form.confirmPassword}
          onChange={update("confirmPassword")}
          error={errors.confirmPassword}
        />
        <Button type="submit" size="lg" fullWidth loading={submitting}>
          Create account
        </Button>
      </form>

      <p className="mt-8 text-center text-sm text-slate-500">
        Already have an account?{" "}
        <Link href={loginHref} className="font-semibold text-brand-700 hover:underline">
          Log in
        </Link>
      </p>
    </>
  );
}
