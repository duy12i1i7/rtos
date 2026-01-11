import React, { useState, useEffect } from 'react';

const API_BASE = '/api';

/**
 * Person Manager Component
 * Manage enrolled persons (add, view, delete)
 */
export function PersonManager() {
    const [persons, setPersons] = useState([]);
    const [loading, setLoading] = useState(false);
    const [showForm, setShowForm] = useState(false);
    const [formData, setFormData] = useState({ name: '', image: null });
    const [error, setError] = useState(null);

    // Fetch persons on mount
    useEffect(() => {
        fetchPersons();
    }, []);

    const fetchPersons = async () => {
        try {
            const response = await fetch(`${API_BASE}/persons`);
            if (response.ok) {
                const data = await response.json();
                setPersons(data.persons);
            }
        } catch (err) {
            console.error('Failed to fetch persons:', err);
        }
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setLoading(true);
        setError(null);

        try {
            const formPayload = new FormData();
            formPayload.append('name', formData.name);
            if (formData.image) {
                formPayload.append('image', formData.image);
            }

            const response = await fetch(`${API_BASE}/persons`, {
                method: 'POST',
                body: formPayload
            });

            if (response.ok) {
                setShowForm(false);
                setFormData({ name: '', image: null });
                fetchPersons();
            } else {
                const data = await response.json();
                setError(data.detail || 'Failed to enroll person');
            }
        } catch (err) {
            setError('Network error');
        } finally {
            setLoading(false);
        }
    };

    const handleDelete = async (personId) => {
        if (!confirm('Are you sure you want to delete this person?')) {
            return;
        }

        try {
            const response = await fetch(`${API_BASE}/persons/${personId}`, {
                method: 'DELETE'
            });

            if (response.ok) {
                fetchPersons();
            }
        } catch (err) {
            console.error('Failed to delete person:', err);
        }
    };

    const getInitial = (name) => {
        return name.charAt(0).toUpperCase();
    };

    return (
        <div className="card person-manager">
            <div className="card-header">
                <h2 className="card-title">👥 Known Persons</h2>
                <button
                    className="btn btn-primary btn-sm"
                    onClick={() => setShowForm(!showForm)}
                >
                    {showForm ? '✕ Cancel' : '+ Add'}
                </button>
            </div>

            {showForm && (
                <form onSubmit={handleSubmit} style={{ marginBottom: '1rem' }}>
                    <div className="form-group">
                        <label className="form-label">Name</label>
                        <input
                            type="text"
                            className="form-input"
                            value={formData.name}
                            onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                            placeholder="Enter person name"
                            required
                        />
                    </div>

                    <div className="form-group">
                        <label className="form-label">Face Photo</label>
                        <input
                            type="file"
                            className="form-input"
                            accept="image/*"
                            onChange={(e) => setFormData({ ...formData, image: e.target.files[0] })}
                            required
                        />
                    </div>

                    {error && (
                        <div style={{
                            color: 'var(--danger)',
                            fontSize: '0.875rem',
                            marginBottom: '1rem'
                        }}>
                            ⚠️ {error}
                        </div>
                    )}

                    <button
                        type="submit"
                        className="btn btn-primary"
                        disabled={loading}
                        style={{ width: '100%' }}
                    >
                        {loading ? 'Enrolling...' : 'Enroll Person'}
                    </button>
                </form>
            )}

            <div className="person-list">
                {persons.length === 0 ? (
                    <div style={{
                        textAlign: 'center',
                        padding: '1.5rem',
                        color: 'var(--text-muted)'
                    }}>
                        No persons enrolled yet
                    </div>
                ) : (
                    persons.map((person) => (
                        <div key={person.id} className="person-item">
                            <div className="person-avatar">
                                {getInitial(person.name)}
                            </div>
                            <div className="person-info">
                                <div className="person-name">{person.name}</div>
                                <div className="person-id">ID: {person.id}</div>
                            </div>
                            <button
                                className="btn btn-danger btn-sm"
                                onClick={() => handleDelete(person.id)}
                            >
                                🗑️
                            </button>
                        </div>
                    ))
                )}
            </div>
        </div>
    );
}
