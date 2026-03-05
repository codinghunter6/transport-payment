import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  CircularProgress,
  Divider,
  Grid,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import SearchIcon from "@mui/icons-material/Search";
import AirlineSeatReclineNormalIcon from "@mui/icons-material/AirlineSeatReclineNormal";
import DirectionsBusIcon from "@mui/icons-material/DirectionsBus";
import PageLayout from "../components/PageLayout";
import { searchRoutes } from "../services/api";
import type { RouteSearchResult } from "../types";

const PASSENGER_ID = "00000000-0000-0000-0000-000000000001"; // TODO: replace with auth

export default function SearchPage() {
  const navigate = useNavigate();
  const [origin, setOrigin] = useState("");
  const [destination, setDestination] = useState("");
  const [departureDate, setDepartureDate] = useState("");
  const [results, setResults] = useState<RouteSearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [searched, setSearched] = useState(false);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setSearched(true);
    try {
      const data = await searchRoutes({ origin, destination, departure_date: departureDate });
      setResults(data);
    } catch {
      setError("Could not load results. Please check your connection and try again.");
    } finally {
      setLoading(false);
    }
  }

  function handleSelect(route: RouteSearchResult) {
    navigate("/booking", { state: { route, passengerId: PASSENGER_ID } });
  }

  return (
    <PageLayout>
      <Typography variant="h4" fontWeight={700} gutterBottom>
        Find Your Trip
      </Typography>
      <Typography color="text.secondary" mb={4}>
        Search available routes and book your seat in seconds.
      </Typography>

      <Card sx={{ mb: 4 }}>
        <CardContent sx={{ p: 3 }}>
          <Box component="form" onSubmit={handleSearch}>
            <Grid container spacing={2} alignItems="flex-end">
              <Grid item xs={12} sm={4}>
                <TextField
                  label="From"
                  fullWidth
                  value={origin}
                  onChange={(e) => setOrigin(e.target.value)}
                  required
                  placeholder="e.g. New York"
                />
              </Grid>
              <Grid item xs={12} sm={4}>
                <TextField
                  label="To"
                  fullWidth
                  value={destination}
                  onChange={(e) => setDestination(e.target.value)}
                  required
                  placeholder="e.g. Boston"
                />
              </Grid>
              <Grid item xs={12} sm={3}>
                <TextField
                  label="Date"
                  type="date"
                  fullWidth
                  value={departureDate}
                  onChange={(e) => setDepartureDate(e.target.value)}
                  required
                  InputLabelProps={{ shrink: true }}
                />
              </Grid>
              <Grid item xs={12} sm={1}>
                <Button
                  type="submit"
                  variant="contained"
                  fullWidth
                  size="large"
                  disabled={loading}
                  startIcon={loading ? <CircularProgress size={18} color="inherit" /> : <SearchIcon />}
                  sx={{ height: 56 }}
                >
                  {loading ? "" : "Search"}
                </Button>
              </Grid>
            </Grid>
          </Box>
        </CardContent>
      </Card>

      {error && <Alert severity="error" sx={{ mb: 3 }}>{error}</Alert>}

      {searched && !loading && results.length === 0 && (
        <Box textAlign="center" py={6}>
          <DirectionsBusIcon sx={{ fontSize: 64, color: "text.disabled", mb: 2 }} />
          <Typography color="text.secondary">No trips found for your search.</Typography>
        </Box>
      )}

      <Stack spacing={2}>
        {results.map((route) => (
          <Card key={route.schedule_id} variant="outlined" sx={{ "&:hover": { borderColor: "primary.main", boxShadow: 3 }, transition: "all 0.2s" }}>
            <CardContent>
              <Grid container alignItems="center" spacing={2}>
                <Grid item xs={12} sm={5}>
                  <Typography variant="h6" fontWeight={700}>
                    {route.origin} → {route.destination}
                  </Typography>
                  <Typography variant="body2" color="text.secondary" mt={0.5}>
                    Departs: {route.departure_at} &nbsp;|&nbsp; Arrives: {route.arrival_at}
                  </Typography>
                </Grid>
                <Grid item xs={6} sm={3}>
                  <Stack direction="row" spacing={1} alignItems="center">
                    <DirectionsBusIcon fontSize="small" color="action" />
                    <Typography variant="body2" textTransform="capitalize">{route.vehicle_type}</Typography>
                  </Stack>
                  <Stack direction="row" spacing={1} alignItems="center" mt={0.5}>
                    <AirlineSeatReclineNormalIcon fontSize="small" color="action" />
                    <Typography variant="body2">{route.available_seats} seats left</Typography>
                  </Stack>
                </Grid>
                <Grid item xs={6} sm={2}>
                  <Typography variant="h5" fontWeight={700} color="primary">
                    {route.currency} {route.base_price}
                  </Typography>
                  <Chip
                    label={route.available_seats > 5 ? "Available" : "Filling fast"}
                    color={route.available_seats > 5 ? "success" : "warning"}
                    size="small"
                    sx={{ mt: 0.5 }}
                  />
                </Grid>
                <Grid item xs={12} sm={2}>
                  <Button
                    variant="contained"
                    fullWidth
                    onClick={() => handleSelect(route)}
                    disabled={route.available_seats === 0}
                  >
                    Select
                  </Button>
                </Grid>
              </Grid>
            </CardContent>
          </Card>
        ))}
      </Stack>
    </PageLayout>
  );
}
