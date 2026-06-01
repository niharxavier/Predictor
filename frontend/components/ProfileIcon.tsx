"use client";

import { useState } from "react";
import { LogOut } from "lucide-react";
import { useAuth } from "@/lib/auth";

export default function ProfileIcon() {
  const { user, signOut } = useAuth();
  const [open, setOpen] = useState(false);
  // Google avatars (lh3.googleusercontent.com) can 403 on referrer; if the
  // image fails to load we fall back to the initials badge.
  const [imgError, setImgError] = useState(false);

  if (!user) return null;

  const name =
    (user.user_metadata?.full_name as string) ||
    (user.user_metadata?.name as string) ||
    user.email ||
    "User";
  const email = user.email ?? "";
  const avatarUrl = user.user_metadata?.avatar_url as string | undefined;

  const initials = name
    .split(" ")
    .map((n) => n[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-2 group"
      >
        {avatarUrl && !imgError ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={avatarUrl}
            alt={name}
            referrerPolicy="no-referrer"
            onError={() => setImgError(true)}
            className="w-10 h-10 rounded-full object-cover"
          />
        ) : (
          <div className="w-10 h-10 rounded-full bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center text-white font-semibold text-sm select-none">
            {initials}
          </div>
        )}
        <span className="text-white font-medium text-sm hidden sm:block group-hover:text-purple-300 transition-colors">
          {name}
        </span>
      </button>

      {open && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setOpen(false)} />
          <div className="absolute right-0 mt-2 w-56 rounded-xl bg-slate-800 border border-white/10 shadow-xl z-20 p-4">
            <div className="flex items-center gap-3 mb-3">
              {avatarUrl && !imgError ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={avatarUrl}
                  alt={name}
                  referrerPolicy="no-referrer"
                  onError={() => setImgError(true)}
                  className="w-12 h-12 rounded-full object-cover"
                />
              ) : (
                <div className="w-12 h-12 rounded-full bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center text-white font-semibold">
                  {initials}
                </div>
              )}
              <div className="min-w-0">
                <p className="text-white font-medium text-sm truncate">{name}</p>
                <p className="text-gray-400 text-xs truncate">{email}</p>
              </div>
            </div>
            <div className="border-t border-white/10 pt-3 space-y-2">
              <div className="flex items-center gap-2">
                <div className="w-2 h-2 rounded-full bg-green-400" />
                <span className="text-gray-400 text-xs">Google connected</span>
              </div>
              <button
                onClick={() => {
                  setOpen(false);
                  void signOut();
                }}
                className="w-full flex items-center gap-2 px-3 py-2 mt-1 text-sm text-gray-300 hover:text-white hover:bg-white/10 rounded-lg transition-colors"
              >
                <LogOut className="w-4 h-4" />
                Sign out
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
