import numpy as np
from typing import List, Tuple
from utils.logger import get_logger

logger = get_logger("LSTMPredictor")

TORCH_AVAILABLE = False
try:
    import torch
    import torch.nn as nn
    TORCH_AVAILABLE = True
except Exception as e:
    logger.warning(f"PyTorch unavailable for LSTM ({e}). Utilizing linear approximations.")

if TORCH_AVAILABLE:
    class StorageLSTM(nn.Module):
        def __init__(self, input_size=1, hidden_size=16, num_layers=1):
            super(StorageLSTM, self).__init__()
            self.isHidden = True
            self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True)
            self.fc = nn.Linear(hidden_size, 1)

        def forward(self, x):
            out, _ = self.lstm(x)
            out = self.fc(out[:, -1, :])
            return out

class TimeSeriesPredictor:
    """Uses a PyTorch LSTM to predict future storage growth based on historical telemetry."""
    def __init__(self):
        self.is_trained = False
        if TORCH_AVAILABLE:
            self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
            self.model = StorageLSTM().to(self.device)
        else:
            self.device = None
            self.model = None
        
    def _prepare_data(self, history: List[float], seq_length: int = 3) -> Tuple[torch.Tensor, torch.Tensor]:
        x, y = [], []
        for i in range(len(history) - seq_length):
            x.append(history[i:i + seq_length])
            y.append(history[i + seq_length])
        
        x_tensor = torch.tensor(x, dtype=torch.float32).unsqueeze(-1).to(self.device)
        y_tensor = torch.tensor(y, dtype=torch.float32).unsqueeze(-1).to(self.device)
        return x_tensor, y_tensor

    def train_or_predict(self, historical_used_gb: List[float], days_to_predict: int = 7) -> float:
        """
        Takes historical C: drive used GB and predicts the value X days in the future.
        If there are not enough data points, returns a simple linear extrapolation.
        """
        # We need at least 5 points to train a meaningful tiny sequence model
        if len(historical_used_gb) < 5 or not TORCH_AVAILABLE:
            if not TORCH_AVAILABLE:
                logger.info("LSTM unavailable. Falling back to basic linear projection.")
            else:
                logger.info("Not enough historical data for LSTM training. Falling back to basic linear projection.")
            if len(historical_used_gb) >= 2:
                # Basic slope
                growth_rate = historical_used_gb[-1] - historical_used_gb[0]
                per_step = growth_rate / len(historical_used_gb)
                return historical_used_gb[-1] + (per_step * days_to_predict)
            return historical_used_gb[-1] if historical_used_gb else 0.0

        try:
            # Normalize data
            data_array = np.array(historical_used_gb)
            mean_val = np.mean(data_array)
            std_val = np.std(data_array)
            if std_val == 0:
                std_val = 1.0 # Prevent div by zero
                
            norm_data = (data_array - mean_val) / std_val
            
            x_train, y_train = self._prepare_data(norm_data.tolist(), seq_length=3)
            
            # Tiny rapid training loop (few-shot)
            optimizer = torch.optim.Adam(self.model.parameters(), lr=0.01)
            criterion = nn.MSELoss()
            
            self.model.train()
            for epoch in range(50):
                optimizer.zero_grad()
                outputs = self.model(x_train)
                loss = criterion(outputs, y_train)
                loss.backward()
                optimizer.step()
                
            # Predict future
            self.model.eval()
            current_seq = norm_data[-3:].tolist()
            predicted_vals = []
            
            with torch.no_grad():
                for _ in range(days_to_predict):
                    seq_tensor = torch.tensor(current_seq, dtype=torch.float32).unsqueeze(0).unsqueeze(-1).to(self.device)
                    pred = self.model(seq_tensor).item()
                    predicted_vals.append(pred)
                    current_seq.pop(0)
                    current_seq.append(pred)
            
            final_pred_norm = predicted_vals[-1]
            final_pred_gb = (final_pred_norm * std_val) + mean_val
            
            return float(final_pred_gb)
            
        except Exception as e:
            logger.error(f"LSTM Prediction failed: {e}")
            return historical_used_gb[-1]
