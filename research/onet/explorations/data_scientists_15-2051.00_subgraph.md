# Multi-Layer O*NET Subgraph: Data Scientists (`15-2051.00`)

- **O*NET Version:** 31.0 (923 data-level occupations)
- **Subgraph Size:** 47 nodes (20 O*NET curated + 26 graph-discovered), 46 ego edges, 179 peer-to-peer edges
- **Default Scoring:** `0.35 × DWA_IDF + 0.30 × IWA_IDF + 0.25 × Software_IDF + 0.10 × Curated`

## Newly Surfaced by Multi-Layer Graph (Not in O*NET's 20 Curated Related Occupations)
| Code | Occupation | JZ | Comp | DWA | IWA | SW (IDF) | Top Rare Shared Tools / Bridges |
|---|---|---:|---:|---:|---:|---:|---|
| `15-1252.00` | Software Developers | 4 | 0.163 | 0.126 | 0.237 | 0.190 | DWA: Prepare data for analysis.; PyTorch; TensorFlow |
| `15-1255.00` | Web and Digital Interface Designers | 4 | 0.160 | 0.083 | 0.292 | 0.174 | DWA: Prepare graphics or other visual representations of information.; Amazon Simple Storage Service S3; Apache Spark |
| `15-1242.00` | Database Administrators | 4 | 0.158 | 0.081 | 0.279 | 0.185 | DWA: Write computer programming code.; PySpark; Apache Airflow |
| `19-2011.00` | Astronomers | 5 | 0.145 | 0.068 | 0.368 | 0.045 | DWA: Apply mathematical principles or statistical approaches to solve problems in scientific or applied fields.; Apache Hadoop; C |
| `15-1253.00` | Software Quality Assurance Analysts and Testers | 4 | 0.145 | 0.135 | 0.223 | 0.121 | DWA: Prepare data for analysis.; RESTful API; Jenkins CI |
| `19-4099.01` | Quality Control Analysts | 3 | 0.136 | 0.118 | 0.289 | 0.031 | DWA: Determine appropriate methods for data analysis.; Atlassian JIRA; C |
| `19-3099.01` | Transportation Planners | 4 | 0.128 | 0.082 | 0.300 | 0.038 | DWA: Analyze data to identify or resolve operational problems.; Microsoft Power BI; Geographic information system GIS systems |
| `15-1299.06` | Digital Forensics Analysts | 4 | 0.128 | 0.041 | 0.265 | 0.136 | DWA: Write computer programming code.; Kubernetes; Management information systems MIS |
| `15-1299.09` | Information Technology Project Managers | 4 | 0.127 | 0.099 | 0.211 | 0.116 | DWA: Prepare analytical reports.; Apache Spark; Scala |
| `15-1254.00` | Web Developers | 3 | 0.125 | 0.036 | 0.209 | 0.197 | DWA: Write computer programming code.; Google Cloud software; RESTful API |
| `19-2012.00` | Physicists | 5 | 0.122 | 0.051 | 0.302 | 0.052 | DWA: Apply mathematical principles or statistical approaches to solve problems in scientific or applied fields.; Statistical software; Git |
| `13-2054.00` | Financial Risk Specialists | 4 | 0.121 | 0.103 | 0.197 | 0.103 | DWA: Advise others on analytical techniques.; PyTorch; Mathematical software |
| `13-1199.04` | Business Continuity Planners | 4 | 0.120 | 0.116 | 0.240 | 0.032 | DWA: Advise others on analytical techniques.; Atlassian Confluence; Atlassian JIRA |
| `13-1081.00` | Logisticians | 4 | 0.119 | 0.117 | 0.248 | 0.015 | DWA: Advise others on analytical techniques.; Microsoft SQL Server; Structured query language SQL |
| `15-1299.07` | Blockchain Engineers | 4 | 0.112 | 0.051 | 0.144 | 0.204 | DWA: Write computer programming code.; RESTful API; Jenkins CI |
| `15-2011.00` | Actuaries | 4 | 0.111 | 0.106 | 0.194 | 0.064 | DWA: Analyze data to identify trends or relationships among variables.; Microsoft Power BI; Statistical software |
| `33-3021.06` | Intelligence Analysts | 4 | 0.109 | 0.062 | 0.177 | 0.138 | DWA: Present research results to others.; TensorFlow; Google Cloud software |
| `13-1161.01` | Search Marketing Strategists | 4 | 0.108 | 0.091 | 0.217 | 0.046 | DWA: Prepare graphics or other visual representations of information.; Google Looker Analytics; Elasticsearch |
| `19-2021.00` | Atmospheric and Space Scientists | 4 | 0.104 | 0.036 | 0.280 | 0.030 | DWA: Write computer programming code.; Perl; UNIX |
| `17-2072.01` | Radio Frequency Identification Device Specialists | 4 | 0.103 | 0.046 | 0.243 | 0.055 | DWA: Update technical knowledge.; Ruby; C# |
| `51-9162.00` | Computer Numerically Controlled Tool Programmers | 2 | 0.093 | 0.000 | 0.310 | 0.000 | IWA: Program computer systems or production equipment.; Microsoft PowerPoint; Microsoft Office software |
| `19-2032.00` | Materials Scientists | 4 | 0.083 | 0.000 | 0.264 | 0.014 | IWA: Develop scientific or mathematical theories or models.; IBM SPSS Statistics; R |
| `51-5111.00` | Prepress Technicians and Workers | 3 | 0.083 | 0.000 | 0.275 | 0.000 | IWA: Program computer systems or production equipment.; Microsoft PowerPoint; Microsoft Office software |
| `25-2023.00` | Career/Technical Education Teachers, Middle School | 4 | 0.072 | 0.000 | 0.014 | 0.270 | IWA: Maintain current knowledge in area of expertise.; Jenkins CI; Amazon Simple Storage Service S3 |
| `15-1299.05` | Information Security Engineers | 4 | 0.069 | 0.000 | 0.034 | 0.235 | IWA: Present research or technical information.; Reporting software; Google Cloud software |
| `11-9041.00` | Architectural and Engineering Managers | 5 | 0.055 | 0.000 | 0.000 | 0.220 | Scala; Elasticsearch; Amazon Elastic Compute Cloud EC2 |

## O*NET Curated Related Occupations (Ranked by Multi-Layer Score)
| Code | Occupation | Tier | JZ | Comp | DWA | IWA | SW (IDF) |
|---|---|---|---:|---:|---:|---:|---:|
| `15-2041.00` | Statisticians | Primary-Short (#1) | 5 | 0.420 | 0.476 | 0.438 | 0.090 |
| `15-2041.01` | Biostatisticians | Primary-Long (#9) | 5 | 0.404 | 0.450 | 0.477 | 0.131 |
| `15-2031.00` | Operations Research Analysts | Primary-Short (#4) | 5 | 0.395 | 0.368 | 0.448 | 0.125 |
| `15-2021.00` | Mathematicians | Primary-Long (#7) | 5 | 0.390 | 0.437 | 0.511 | 0.055 |
| `15-1299.02` | Geographic Information Systems Technologists and Technicians | Supplemental (#16) | 4 | 0.311 | 0.294 | 0.436 | 0.149 |
| `13-2099.01` | Financial Quantitative Analysts | Primary-Short (#3) | 5 | 0.262 | 0.140 | 0.220 | 0.186 |
| `43-9111.00` | Statistical Assistants | Primary-Short (#2) | 4 | 0.251 | 0.114 | 0.323 | 0.059 |
| `13-1111.00` | Management Analysts | Supplemental (#13) | 4 | 0.227 | 0.113 | 0.314 | 0.213 |
| `15-1221.00` | Computer and Information Research Scientists | Primary-Long (#8) | 5 | 0.223 | 0.094 | 0.154 | 0.296 |
| `15-2051.01` | Business Intelligence Analysts | Primary-Long (#10) | 4 | 0.214 | 0.070 | 0.198 | 0.241 |
| `15-1243.01` | Data Warehousing Specialists | Supplemental (#18) | 4 | 0.199 | 0.090 | 0.298 | 0.152 |
| `15-1211.00` | Computer Systems Analysts | Supplemental (#17) | 4 | 0.173 | 0.079 | 0.222 | 0.155 |
| `15-1243.00` | Database Architects | Supplemental (#11) | 4 | 0.169 | 0.073 | 0.224 | 0.147 |
| `19-1029.01` | Bioinformatics Scientists | Primary-Short (#5) | 5 | 0.169 | 0.000 | 0.120 | 0.131 |
| `15-2051.02` | Clinical Data Managers | Supplemental (#12) | 4 | 0.168 | 0.158 | 0.210 | 0.040 |
| `15-2099.01` | Bioinformatics Technicians | Primary-Long (#6) | 4 | 0.166 | 0.000 | 0.241 | 0.093 |
| `19-4061.00` | Social Science Research Assistants | Supplemental (#14) | 4 | 0.118 | 0.061 | 0.097 | 0.111 |
| `17-2031.00` | Bioengineers and Biomedical Engineers | Supplemental (#19) | 4 | 0.113 | 0.044 | 0.168 | 0.030 |
| `19-3022.00` | Survey Researchers | Supplemental (#15) | 5 | 0.075 | 0.000 | 0.090 | 0.032 |
| `13-1161.00` | Market Research Analysts and Marketing Specialists | Supplemental (#20) | 4 | 0.068 | 0.000 | 0.042 | 0.060 |
