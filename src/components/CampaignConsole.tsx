import { useEffect, useState } from 'react';
import { Phone, Users, ShieldAlert, CheckCircle } from 'lucide-react';

interface Patient {
  name: string;
  phone: string;
  campaign_id: string;
  language: string;
  status: string;
}

interface Campaign {
  id: string;
  name: string;
  description: string;
}

interface CampaignConsoleProps {
  onTriggerCall: (patientName: string, phone: string, campaignId: string, language: string) => void;
  activeCallPhone: string | null;
}

export default function CampaignConsole({ onTriggerCall, activeCallPhone }: CampaignConsoleProps) {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [patients, setPatients] = useState<Patient[]>([]);
  const [loading, setLoading] = useState(true);

  // Sync and poll campaign list from backend
  const refreshCampaigns = async () => {
    try {
      const res = await fetch('/api/campaigns');
      if (res.ok) {
        const data = await res.json();
        setCampaigns(data.campaigns);
        setPatients(data.patients);
      }
    } catch (e) {
      console.error('Failed to load campaigns list: ', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    refreshCampaigns();
    
    // Poll every 4 seconds to sync status
    const timer = setInterval(refreshCampaigns, 4000);
    return () => clearInterval(timer);
  }, []);

  const handleLaunch = async (patient: Patient) => {
    try {
      const res = await fetch('/api/campaigns/trigger', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          phone: patient.phone,
          campaign_id: patient.campaign_id
        })
      });
      if (res.ok) {
        await res.json();
        // Invoke call state callback in parent App.tsx
        onTriggerCall(patient.name, patient.phone, patient.campaign_id, patient.language);
        refreshCampaigns();
      }
    } catch (e) {
      console.error('Failed to trigger outbound campaign call: ', e);
    }
  };

  return (
    <div className="glass-panel" style={{ padding: '1.5rem', display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <h3 style={{ fontSize: '1.1rem', display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
        <Users size={18} style={{ color: 'var(--accent-blue)' }} />
        Proactive Outbound Campaigns
      </h3>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
        {loading ? (
          <div style={{ fontSize: '0.85rem', color: 'var(--text-muted)' }}>Loading campaign list...</div>
        ) : (
          patients.map((patient) => {
            const camp = campaigns.find(c => c.id === patient.campaign_id);
            const isCalling = patient.phone === activeCallPhone;
            const isCompleted = patient.status === 'completed';

            return (
              <div key={patient.phone} className="campaign-item">
                <div className="campaign-item-header">
                  <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>{patient.name}</span>
                  <span 
                    style={{ 
                      fontSize: '0.65rem', 
                      background: 'rgba(255,255,255,0.05)', 
                      padding: '0.15rem 0.4rem', 
                      borderRadius: '4px',
                      color: 'var(--text-muted)'
                    }}
                  >
                    {patient.language}
                  </span>
                </div>

                <div className="campaign-desc">
                  <strong>{camp?.name}</strong>: {camp?.description}
                </div>

                <div 
                  style={{ 
                    display: 'flex', 
                    justifyContent: 'space-between', 
                    alignItems: 'center',
                    marginTop: '0.25rem'
                  }}
                >
                  <span style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                    Phone: {patient.phone}
                  </span>
                  
                  {isCalling ? (
                    <span 
                      style={{ 
                        fontSize: '0.75rem', 
                        color: 'var(--accent-cyan)', 
                        display: 'flex', 
                        alignItems: 'center', 
                        gap: '0.25rem',
                        fontWeight: 600
                      }}
                    >
                      <Phone size={12} className="logo-icon" style={{ padding: 0, background: 'none', boxShadow: 'none' }} />
                      Active Call...
                    </span>
                  ) : isCompleted ? (
                    <span 
                      style={{ 
                        fontSize: '0.75rem', 
                        color: 'var(--accent-emerald)', 
                        display: 'flex', 
                        alignItems: 'center', 
                        gap: '0.25rem'
                      }}
                    >
                      <CheckCircle size={12} />
                      Concluded
                    </span>
                  ) : (
                    <button 
                      className="trigger-campaign-btn"
                      onClick={() => handleLaunch(patient)}
                      disabled={!!activeCallPhone}
                    >
                      Trigger Call
                    </button>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      <div 
        style={{ 
          fontSize: '0.72rem', 
          color: 'var(--text-muted)', 
          background: 'rgba(244,63,94,0.04)',
          border: '1px solid rgba(244,63,94,0.08)',
          borderRadius: '8px',
          padding: '0.75rem',
          display: 'flex',
          gap: '0.4rem',
          alignItems: 'flex-start'
        }}
      >
        <ShieldAlert size={16} style={{ color: 'var(--accent-rose)', flexShrink: 0 }} />
        <span>
          <strong>Simulated Outbound Campaign:</strong> Triggering a call opens an overlay prompting you to accept a call. On connection, the AI agent proactively starts speaking using your regional language!
        </span>
      </div>
    </div>
  );
}
