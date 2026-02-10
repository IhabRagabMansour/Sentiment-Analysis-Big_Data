import { useState, useEffect, useRef } from "react";
import { PieChart, Pie, Cell, Legend, ResponsiveContainer, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip } from "recharts";
import { ArrowRight, ThumbsUp, ThumbsDown, TrendingUp } from "lucide-react";

const COLORS = ["#00C49F", "#FF4444"];

// Generate UUID with fallback for older browsers
function generateUUID() {
  if (typeof crypto !== 'undefined' && crypto.randomUUID) {
    return crypto.randomUUID();
  }
  
  // Fallback for older browsers
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    const r = Math.random() * 16 | 0;
    const v = c == 'x' ? r : (r & 0x3 | 0x8);
    return v.toString(16);
  });
}

// Generate or get existing client_id (using sessionStorage for refresh persistence)
let clientId = sessionStorage.getItem("client_id") || generateUUID();
sessionStorage.setItem("client_id", clientId);

export default function App() {
  const [keywords, setKeywords] = useState([]);
  const [input1, setInput1] = useState("");
  const [input2, setInput2] = useState("");
  const [stats, setStats] = useState({});
  const [trendData, setTrendData] = useState({});
  const [loading, setLoading] = useState(false);
  const [connected, setConnected] = useState(false);
  const socketRef = useRef(null);

  useEffect(() => {
    // Try to restore previous session data
    const savedKeywords = sessionStorage.getItem("saved_keywords");
    const savedInput1 = sessionStorage.getItem("saved_input1");
    const savedInput2 = sessionStorage.getItem("saved_input2");
    
    if (savedKeywords && savedInput1 && savedInput2) {
      const parsedKeywords = JSON.parse(savedKeywords);
      setKeywords(parsedKeywords);
      setInput1(savedInput1);
      setInput2(savedInput2);
      
      // Restore stats and trend data
      restoreSessionData(parsedKeywords);
    }
    
    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsHost = window.location.host;
    const socket = new WebSocket(`${wsProtocol}//${wsHost}/ws`);
    socketRef.current = socket;
    
    socket.onopen = () => {
      console.log("Connected to WebSocket server");
      // Send client_id to server after connection
      socket.send(JSON.stringify({ client_id: clientId }));
    };
    
    socket.onmessage = (event) => {
      const data = JSON.parse(event.data);
      console.log("📡 WebSocket message received:", data);
      
      // Handle connection confirmation
      if (data.status === "connected") {
        setConnected(true);
        console.log(`Connected as client: ${data.client_id}`);
        return;
      }
      
      // Handle sentiment updates
      if (data.keyword && data.stats) {
        setStats((prev) => ({ ...prev, [data.keyword]: data.stats }));
        
        // Fetch updated trend data when stats change
        fetchTrendData(data.keyword);
      }
    };
    
    socket.onerror = (error) => {
      console.error("WebSocket error:", error);
      setConnected(false);
    };
    
    socket.onclose = () => {
      console.log("WebSocket connection closed");
      setConnected(false);
    };
    
    return () => {
      if (socket.readyState === WebSocket.OPEN) {
        socket.close();
      }
    };
  }, []);

  const restoreSessionData = async (keywordList) => {
    try {
      // Restore keyword registration
      await fetch("/api/set_keywords", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ client_id: clientId, keywords: keywordList }),
      });
      
      // Restore stats
      const query = keywordList.join(",");
      const statRes = await fetch(`/api/sentiment_stats?keywords=${query}&client_id=${clientId}`);
      const statJson = await statRes.json();
      setStats(statJson);
      
      // Restore trend data
      await Promise.all(keywordList.map(keyword => 
        fetchTrendData(keyword.toLowerCase())
      ));
      
      console.log("Session data restored successfully");
    } catch (error) {
      console.error("Error restoring session data:", error);
    }
  };

  const fetchTrendData = async (keyword) => {
    try {
      const res = await fetch(`/api/sentiment_trend?keyword=${keyword}&client_id=${clientId}`);
      const data = await res.json();
      
      // Transform data for chart
      const chartData = data.map(point => ({
        timestamp: new Date(point.timestamp * 1000).toLocaleTimeString(),
        positive: point.positive,
        negative: point.negative,
        total: point.positive + point.negative
      }));
      
      setTrendData(prev => ({ ...prev, [keyword]: chartData }));
    } catch (error) {
      console.error("Error fetching trend data:", error);
    }
  };

  const updateKeywords = async () => {
    if (!input1.trim() || !input2.trim()) return;
    
    setLoading(true);
    try {
      const res = await fetch("/api/set_keywords", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ client_id: clientId, keywords: [input1, input2] }),
      });
      
      if (res.ok) {
        setKeywords([input1, input2]);
        
        // Save to session storage for refresh persistence
        sessionStorage.setItem("saved_keywords", JSON.stringify([input1, input2]));
        sessionStorage.setItem("saved_input1", input1);
        sessionStorage.setItem("saved_input2", input2);
        
        const query = [input1, input2].join(",");
        const statRes = await fetch(`/api/sentiment_stats?keywords=${query}&client_id=${clientId}`);
        const statJson = await statRes.json();
        setStats(statJson);
        setStats(statJson);
        
        // Fetch trend data for both keywords
        await Promise.all([
          fetchTrendData(input1.toLowerCase()),
          fetchTrendData(input2.toLowerCase())
        ]);
      }
    } catch (error) {
      console.error("Error updating keywords:", error);
    } finally {
      setLoading(false);
    }
  };

  const getChartData = (k) => {
    const d = stats[k] || { positive: 0, negative: 0 };
    return [
      { name: "Positive", value: d.positive || 0 },
      { name: "Negative", value: d.negative || 0 },
    ];
  };

  const getPercent = (k) => {
    const d = stats[k];
    if (!d) return 0;
    const total = d.positive + d.negative;
    return total ? Math.round((d.positive / total) * 100) : 0;
  };

  const renderCustomizedLabel = ({ cx, cy, midAngle, innerRadius, outerRadius, percent, name, index }) => {
    const RADIAN = Math.PI / 180;
    const radius = innerRadius + (outerRadius - innerRadius) * 0.5;
    const x = cx + radius * Math.cos(-midAngle * RADIAN);
    const y = cy + radius * Math.sin(-midAngle * RADIAN);

    return (
      <text 
        x={x} 
        y={y} 
        fill="#000" 
        textAnchor="middle" 
        dominantBaseline="central"
        fontSize="14"
        fontWeight="bold"
        stroke="#fff"
        strokeWidth="0.5"
      >
        {`${(percent * 100).toFixed(0)}%`}
      </text>
    );
  };

  const getTotalMentions = (k) => {
    const d = stats[k];
    if (!d) return 0;
    return d.positive + d.negative;
  };

  const CustomTooltip = ({ active, payload, label }) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-white p-3 border border-gray-300 rounded-lg shadow-lg">
          <p className="text-sm font-medium">{`Time: ${label}`}</p>
          {payload.map((entry, index) => (
            <p key={index} className="text-sm" style={{ color: entry.color }}>
              {`${entry.dataKey}: ${entry.value}`}
            </p>
          ))}
        </div>
      );
    }
    return null;
  };

  return (
    <div className="min-h-screen bg-gray-100 p-8">
      <div className="max-w-6xl mx-auto">
        <div className="bg-white rounded-lg shadow-md p-6 mb-8">
          <div className="flex items-center justify-between mb-6">
            <h1 className="text-2xl font-bold text-gray-800">Sentiment Tracker</h1>
            <div className="flex items-center gap-2">
              <div className={`w-3 h-3 rounded-full ${connected ? 'bg-green-500' : 'bg-red-500'}`}></div>
              <span className="text-sm text-gray-600">
                {connected ? 'Connected' : 'Disconnected'}
              </span>
            </div>
          </div>
          
          <div className="flex flex-col sm:flex-row gap-4 mb-6">
            <div className="flex-1">
              <label className="block text-sm font-medium text-gray-700 mb-1">Keyword 1</label>
              <input 
                value={input1} 
                onChange={(e) => setInput1(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                placeholder="Enter keyword"
              />
            </div>
            <div className="flex-1">
              <label className="block text-sm font-medium text-gray-700 mb-1">Keyword 2</label>
              <input 
                value={input2} 
                onChange={(e) => setInput2(e.target.value)}
                className="w-full px-4 py-2 border border-gray-300 rounded-md focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                placeholder="Enter keyword"
              />
            </div>
            <div className="flex items-end">
              <button 
                onClick={updateKeywords}
                disabled={loading || !connected}
                className="px-6 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 flex items-center gap-2"
              >
                {loading ? "Updating..." : "Track"}
                {!loading && <ArrowRight size={18} />}
              </button>
            </div>
          </div>

          <div className="text-xs text-gray-500">
            Client ID: {clientId}
          </div>
        </div>

        {keywords.length > 0 && (
          <div className="space-y-8">
            {/* Pie Charts Section */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {keywords.map((k) => (
                <div key={k} className="bg-white rounded-lg shadow-md p-6">
                  <h2 className="text-xl font-bold mb-4 text-gray-800 text-center capitalize">{k}</h2>
                  
                  <div className="mb-4">
                    <div className="mx-auto h-64 w-full flex justify-center items-center">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie
                            data={getChartData(k.toLowerCase())}
                            cx="50%"
                            cy="50%"
                            innerRadius={60}
                            outerRadius={80}
                            fill="#8884d8"
                            paddingAngle={5}
                            dataKey="value"
                            label={renderCustomizedLabel}
                            labelLine={false}
                          >
                            {getChartData(k.toLowerCase()).map((entry, index) => (
                              <Cell 
                                key={`cell-${index}`} 
                                fill={COLORS[index % COLORS.length]} 
                                strokeWidth={2}
                              />
                            ))}
                          </Pie>
                          <Legend 
                            verticalAlign="bottom" 
                            height={36}
                            formatter={(value) => <span className="text-sm">{value}</span>}
                          />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                  
                  <div className="mt-4 text-center">
                    <div className="text-lg font-medium">
                      Sentiment Score: <span className="font-bold">{getPercent(k.toLowerCase())}% Positive</span>
                    </div>
                    <div className="text-sm text-gray-500 mt-1">
                      {getTotalMentions(k.toLowerCase())} total mentions
                    </div>
                  </div>
                  
                  <div className="grid grid-cols-2 gap-4 mt-6">
                    <div className="bg-green-50 p-4 rounded-lg border border-green-200">
                      <div className="flex items-center gap-2">
                        <ThumbsUp className="text-green-600" size={20} />
                        <span className="text-green-600 font-medium">Positive</span>
                      </div>
                      <div className="mt-2 text-2xl font-bold">{stats[k.toLowerCase()]?.positive || 0}</div>
                    </div>
                    
                    <div className="bg-red-50 p-4 rounded-lg border border-red-200">
                      <div className="flex items-center gap-2">
                        <ThumbsDown className="text-red-600" size={20} />
                        <span className="text-red-600 font-medium">Negative</span>
                      </div>
                      <div className="mt-2 text-2xl font-bold">{stats[k.toLowerCase()]?.negative || 0}</div>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Trend Charts Section */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {keywords.map((k) => (
                <div key={`trend-${k}`} className="bg-white rounded-lg shadow-md p-6">
                  <div className="flex items-center gap-2 mb-4">
                    <TrendingUp className="text-blue-600" size={24} />
                    <h2 className="text-xl font-bold text-gray-800 capitalize">{k} - Sentiment Trend Over Time</h2>
                  </div>
                  
                  {trendData[k.toLowerCase()] && trendData[k.toLowerCase()].length > 0 ? (
                    <div className="h-80">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={trendData[k.toLowerCase()]}>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis 
                            dataKey="timestamp" 
                            tick={{ fontSize: 12 }}
                            interval="preserveStartEnd"
                          />
                          <YAxis />
                          <Tooltip content={<CustomTooltip />} />
                          <Legend />
                          <Line 
                            type="monotone" 
                            dataKey="positive" 
                            stroke="#00C49F" 
                            strokeWidth={2}
                            dot={trendData[k.toLowerCase()].length <= 10 ? { fill: '#00C49F', strokeWidth: 2, r: 4 } : false}
                            name="Positive"
                          />
                          <Line 
                            type="monotone" 
                            dataKey="negative" 
                            stroke="#FF4444" 
                            strokeWidth={2}
                            dot={trendData[k.toLowerCase()].length <= 10 ? { fill: '#FF4444', strokeWidth: 2, r: 4 } : false}
                            name="Negative"
                          />
                          <Line 
                            type="monotone" 
                            dataKey="total" 
                            stroke="#8884d8" 
                            strokeWidth={1.5}
                            strokeDasharray="5 5"
                            dot={trendData[k.toLowerCase()].length <= 10 ? { fill: '#8884d8', strokeWidth: 2, r: 3 } : false}
                            name="Total"
                          />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  ) : (
                    <div className="h-80 flex items-center justify-center text-gray-500">
                      <div className="text-center">
                        <TrendingUp size={48} className="mx-auto mb-4 opacity-50" />
                        <p>No trend data available yet</p>
                        <p className="text-sm">Data will appear as sentiment is tracked</p>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}