"use client";

import { useEffect, useState } from "react";

interface UserProfile {
  name: string;
  email: string;
}

export default function ProfileIcon() {
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    fetch("http://localhost:8001/api/auth/me")
      .then((r) => r.json())
      .then((data) => {
        if (data.email) setProfile(data);
      })
      .catch(() => {});
  }, []);

  if (!profile) return null;

  const initials = profile.name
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
        <div className="w-10 h-10 rounded-full bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center text-white font-semibold text-sm select-none">
          {initials}
        </div>
        <span className="text-white font-medium text-sm hidden sm:block group-hover:text-purple-300 transition-colors">
          {profile.name}
        </span>
      </button>

      {open && (
        <>
          <div
            className="fixed inset-0 z-10"
            onClick={() => setOpen(false)}
          />
          <div className="absolute right-0 mt-2 w-56 rounded-xl bg-slate-800 border border-white/10 shadow-xl z-20 p-4">
            <div className="flex items-center gap-3 mb-3">
              <div className="w-12 h-12 rounded-full bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center text-white font-semibold">
                {initials}
              </div>
              <div className="min-w-0">
                <p className="text-white font-medium text-sm truncate">{profile.name}</p>
                <p className="text-gray-400 text-xs truncate">{profile.email}</p>
              </div>
            </div>
            <div className="border-t border-white/10 pt-3">
              <div className="flex items-center gap-2">
                <div className="w-2 h-2 rounded-full bg-green-400" />
                <span className="text-gray-400 text-xs">Google connected</span>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
