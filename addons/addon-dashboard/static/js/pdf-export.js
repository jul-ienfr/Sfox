/**
 * Module d'export PDF pour Dashboard SwiftFox
 * Génère des rapports PDF à partir des données du dashboard.
 * Utilise jsPDF (CDN) pour la génération.
 */

class PDFExporter {
    constructor() {
        this.jsPDF = null;
        this.loaded = false;
        this.colors = {
            primary: [99, 102, 241],      // Indigo
            success: [34, 197, 94],       // Green
            danger: [239, 68, 68],        // Red
            warning: [245, 158, 11],      // Amber
            text: [30, 30, 30],           // Dark
            textLight: [100, 100, 100],   // Gray
            background: [249, 250, 251]   // Light gray
        };
    }
    
    /**
     * Charger jsPDF depuis CDN si nécessaire
     */
    async loadLibrary() {
        if (this.loaded && this.jsPDF) {
            return;
        }
        
        return new Promise((resolve, reject) => {
            if (window.jspdf) {
                this.jsPDF = window.jspdf.jsPDF;
                this.loaded = true;
                resolve();
                return;
            }
            
            const script = document.createElement('script');
            script.src = 'https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js';
            script.onload = () => {
                this.jsPDF = window.jspdf.jsPDF;
                this.loaded = true;
                resolve();
            };
            script.onerror = () => reject(new Error('Failed to load jsPDF'));
            document.head.appendChild(script);
        });
    }
    
    /**
     * Générer un rapport Analytics
     */
    async generateAnalyticsReport(data) {
        await this.loadLibrary();
        
        const doc = new this.jsPDF();
        const pageWidth = doc.internal.pageSize.getWidth();
        let y = 20;
        
        // En-tête
        doc.setFillColor(...this.colors.primary);
        doc.rect(0, 0, pageWidth, 35, 'F');
        
        doc.setTextColor(255, 255, 255);
        doc.setFontSize(24);
        doc.setFont('helvetica', 'bold');
        doc.text('SwiftFox Analytics Report', 15, 22);
        
        doc.setFontSize(10);
        doc.setFont('helvetica', 'normal');
        doc.text(`Généré le ${new Date().toLocaleString('fr-FR')}`, 15, 30);
        
        y = 50;
        
        // KPIs
        doc.setTextColor(...this.colors.text);
        doc.setFontSize(16);
        doc.setFont('helvetica', 'bold');
        doc.text('Résumé des Performances', 15, y);
        y += 10;
        
        const kpis = [
            { label: 'Total Runs', value: data.runs?.length || 0, color: this.colors.primary },
            { label: 'Succès', value: data.success_count || 0, color: this.colors.success },
            { label: 'Échecs', value: data.failure_count || 0, color: this.colors.danger },
            { label: 'En cours', value: data.running_count || 0, color: this.colors.warning }
        ];
        
        const kpiWidth = (pageWidth - 30) / 4;
        kpis.forEach((kpi, i) => {
            const x = 15 + (i * kpiWidth);
            
            // Box
            doc.setFillColor(...this.colors.background);
            doc.roundedRect(x, y, kpiWidth - 5, 25, 3, 3, 'F');
            
            // Value
            doc.setTextColor(...kpi.color);
            doc.setFontSize(18);
            doc.setFont('helvetica', 'bold');
            doc.text(String(kpi.value), x + (kpiWidth - 5) / 2, y + 12, { align: 'center' });
            
            // Label
            doc.setTextColor(...this.colors.textLight);
            doc.setFontSize(9);
            doc.setFont('helvetica', 'normal');
            doc.text(kpi.label, x + (kpiWidth - 5) / 2, y + 20, { align: 'center' });
        });
        
        y += 35;
        
        // Taux de succès
        if (data.runs?.length > 0) {
            const successRate = ((data.success_count || 0) / data.runs.length * 100).toFixed(1);
            
            doc.setTextColor(...this.colors.text);
            doc.setFontSize(14);
            doc.setFont('helvetica', 'bold');
            doc.text('Taux de Succès', 15, y);
            y += 8;
            
            // Barre de progression
            const barWidth = pageWidth - 30;
            doc.setFillColor(...this.colors.background);
            doc.roundedRect(15, y, barWidth, 10, 2, 2, 'F');
            
            doc.setFillColor(...this.colors.success);
            doc.roundedRect(15, y, barWidth * (successRate / 100), 10, 2, 2, 'F');
            
            doc.setTextColor(255, 255, 255);
            doc.setFontSize(10);
            doc.text(`${successRate}%`, 15 + barWidth / 2, y + 7, { align: 'center' });
            
            y += 20;
        }
        
        // Tableau des derniers runs
        if (data.runs?.length > 0) {
            doc.setTextColor(...this.colors.text);
            doc.setFontSize(14);
            doc.setFont('helvetica', 'bold');
            doc.text('Derniers Runs', 15, y);
            y += 8;
            
            // En-têtes tableau
            const cols = [
                { header: 'Date', width: 45 },
                { header: 'Profil', width: 40 },
                { header: 'URL', width: 70 },
                { header: 'Status', width: 25 }
            ];
            
            doc.setFillColor(...this.colors.primary);
            doc.rect(15, y, pageWidth - 30, 8, 'F');
            
            doc.setTextColor(255, 255, 255);
            doc.setFontSize(9);
            doc.setFont('helvetica', 'bold');
            
            let x = 17;
            cols.forEach(col => {
                doc.text(col.header, x, y + 5.5);
                x += col.width;
            });
            
            y += 10;
            
            // Lignes du tableau (max 15)
            const runs = data.runs.slice(0, 15);
            doc.setFont('helvetica', 'normal');
            
            runs.forEach((run, i) => {
                // Vérifier si on doit créer une nouvelle page
                if (y > 270) {
                    doc.addPage();
                    y = 20;
                }
                
                // Alternance couleur de fond
                if (i % 2 === 0) {
                    doc.setFillColor(...this.colors.background);
                    doc.rect(15, y - 4, pageWidth - 30, 7, 'F');
                }
                
                doc.setTextColor(...this.colors.text);
                doc.setFontSize(8);
                
                x = 17;
                
                // Date
                const date = run.started_at ? new Date(run.started_at).toLocaleString('fr-FR', {
                    day: '2-digit', month: '2-digit', year: '2-digit',
                    hour: '2-digit', minute: '2-digit'
                }) : '-';
                doc.text(date, x, y);
                x += cols[0].width;
                
                // Profil
                const profile = (run.profile || '-').substring(0, 15);
                doc.text(profile, x, y);
                x += cols[1].width;
                
                // URL
                const url = ((run.urls || [''])[0] || '-').substring(0, 35);
                doc.text(url, x, y);
                x += cols[2].width;
                
                // Status
                const status = run.status || '-';
                if (status === 'success') {
                    doc.setTextColor(...this.colors.success);
                } else if (status === 'failure') {
                    doc.setTextColor(...this.colors.danger);
                } else {
                    doc.setTextColor(...this.colors.warning);
                }
                doc.text(status, x, y);
                
                y += 7;
            });
        }
        
        // Pied de page
        this.addFooter(doc);
        
        return doc;
    }
    
    /**
     * Générer un rapport Profils
     */
    async generateProfilesReport(profiles) {
        await this.loadLibrary();
        
        const doc = new this.jsPDF();
        const pageWidth = doc.internal.pageSize.getWidth();
        let y = 20;
        
        // En-tête
        doc.setFillColor(...this.colors.primary);
        doc.rect(0, 0, pageWidth, 35, 'F');
        
        doc.setTextColor(255, 255, 255);
        doc.setFontSize(24);
        doc.setFont('helvetica', 'bold');
        doc.text('SwiftFox Profiles Report', 15, 22);
        
        doc.setFontSize(10);
        doc.setFont('helvetica', 'normal');
        doc.text(`${profiles.length} profil(s) • ${new Date().toLocaleString('fr-FR')}`, 15, 30);
        
        y = 50;
        
        // Liste des profils
        profiles.forEach((profile, i) => {
            if (y > 250) {
                doc.addPage();
                y = 20;
            }
            
            // Card du profil
            doc.setFillColor(...this.colors.background);
            doc.roundedRect(15, y, pageWidth - 30, 35, 3, 3, 'F');
            
            // Nom
            doc.setTextColor(...this.colors.text);
            doc.setFontSize(12);
            doc.setFont('helvetica', 'bold');
            doc.text(profile.name || `Profil ${i + 1}`, 20, y + 10);
            
            // Email
            if (profile.email || profile.identity?.email) {
                doc.setTextColor(...this.colors.textLight);
                doc.setFontSize(10);
                doc.setFont('helvetica', 'normal');
                doc.text(`Email: ${profile.email || profile.identity?.email}`, 20, y + 18);
            }
            
            // Nom complet
            const fullName = [
                profile.first_name || profile.identity?.first_name,
                profile.last_name || profile.identity?.last_name
            ].filter(Boolean).join(' ');
            
            if (fullName) {
                doc.text(`Nom: ${fullName}`, 20, y + 26);
            }
            
            // Date création
            if (profile.created) {
                doc.setFontSize(8);
                const created = new Date(profile.created).toLocaleDateString('fr-FR');
                doc.text(`Créé le ${created}`, pageWidth - 50, y + 10);
            }
            
            y += 42;
        });
        
        this.addFooter(doc);
        return doc;
    }
    
    /**
     * Générer un rapport Configs
     */
    async generateConfigsReport(configs) {
        await this.loadLibrary();
        
        const doc = new this.jsPDF();
        const pageWidth = doc.internal.pageSize.getWidth();
        let y = 20;
        
        // En-tête
        doc.setFillColor(...this.colors.primary);
        doc.rect(0, 0, pageWidth, 35, 'F');
        
        doc.setTextColor(255, 255, 255);
        doc.setFontSize(24);
        doc.setFont('helvetica', 'bold');
        doc.text('SwiftFox Configs Report', 15, 22);
        
        doc.setFontSize(10);
        doc.setFont('helvetica', 'normal');
        doc.text(`${configs.length} configuration(s) • ${new Date().toLocaleString('fr-FR')}`, 15, 30);
        
        y = 50;
        
        // Tableau
        const cols = [
            { header: 'Nom', width: 60 },
            { header: 'Domaines', width: 60 },
            { header: 'Phases', width: 25 },
            { header: 'Modifié', width: 35 }
        ];
        
        // En-têtes
        doc.setFillColor(...this.colors.primary);
        doc.rect(15, y, pageWidth - 30, 8, 'F');
        
        doc.setTextColor(255, 255, 255);
        doc.setFontSize(9);
        doc.setFont('helvetica', 'bold');
        
        let x = 17;
        cols.forEach(col => {
            doc.text(col.header, x, y + 5.5);
            x += col.width;
        });
        
        y += 10;
        
        // Lignes
        doc.setFont('helvetica', 'normal');
        
        configs.forEach((config, i) => {
            if (y > 270) {
                doc.addPage();
                y = 20;
            }
            
            if (i % 2 === 0) {
                doc.setFillColor(...this.colors.background);
                doc.rect(15, y - 4, pageWidth - 30, 7, 'F');
            }
            
            doc.setTextColor(...this.colors.text);
            doc.setFontSize(8);
            
            x = 17;
            
            doc.text((config.name || '-').substring(0, 25), x, y);
            x += cols[0].width;
            
            const domains = (config.domains || []).join(', ').substring(0, 25);
            doc.text(domains || '-', x, y);
            x += cols[1].width;
            
            doc.text(String(config.phases_count || 0), x, y);
            x += cols[2].width;
            
            const modified = config.modified ? 
                new Date(config.modified).toLocaleDateString('fr-FR') : '-';
            doc.text(modified, x, y);
            
            y += 7;
        });
        
        this.addFooter(doc);
        return doc;
    }
    
    /**
     * Ajouter un pied de page
     */
    addFooter(doc) {
        const pageCount = doc.internal.getNumberOfPages();
        const pageHeight = doc.internal.pageSize.getHeight();
        const pageWidth = doc.internal.pageSize.getWidth();
        
        for (let i = 1; i <= pageCount; i++) {
            doc.setPage(i);
            
            doc.setFillColor(...this.colors.background);
            doc.rect(0, pageHeight - 15, pageWidth, 15, 'F');
            
            doc.setTextColor(...this.colors.textLight);
            doc.setFontSize(8);
            doc.setFont('helvetica', 'normal');
            
            doc.text('SwiftFox Dashboard', 15, pageHeight - 6);
            doc.text(`Page ${i} / ${pageCount}`, pageWidth - 30, pageHeight - 6);
        }
    }
    
    /**
     * Télécharger le PDF
     */
    download(doc, filename) {
        doc.save(filename);
    }
    
    /**
     * Ouvrir dans un nouvel onglet
     */
    openInNewTab(doc) {
        const blob = doc.output('blob');
        const url = URL.createObjectURL(blob);
        window.open(url, '_blank');
    }
}

// Instance globale
window.pdfExporter = new PDFExporter();

// Export pour modules ES6
if (typeof module !== 'undefined' && module.exports) {
    module.exports = PDFExporter;
}
